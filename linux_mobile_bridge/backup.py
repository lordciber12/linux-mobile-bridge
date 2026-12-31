"""``lmb backup``: create, list, verify and restore-plan.

Backups are written to this computer only and are never uploaded. There is no
code path here that restores a backup to a device: ``restore-plan`` only prints text.
"""

import datetime
import hashlib
import json
import os
import re
import sys

from . import __version__, redact
from .i18n import t
from .safety import confirmation_ok

DEFAULT_FOLDERS = "/sdcard/DCIM,/sdcard/Pictures,/sdcard/Download"
MANIFEST = "manifest.sha256"
CONSENT = "consent.json"
PULL_TIMEOUT = 6 * 3600


class BackupError(Exception):
    """Same shape as cli.CliError: a message key, an exit code and format arguments."""

    def __init__(self, key, code=1, **kw):
        Exception.__init__(self, key)
        self.key, self.code, self.kw = key, code, kw


def default_root():
    return os.path.join(os.path.expanduser("~"), "LinuxMobileBridge", "backups")


def _safe_name(device_id):
    return re.sub(r"[^A-Za-z0-9._-]", "_", redact.mask_id(device_id).replace("*", "x"))


def default_dest(device):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return os.path.join(default_root(), "%s-%s" % (_safe_name(device["id"]), stamp))


def parse_folders(text):
    folders = []
    for raw in text.split(","):
        raw = raw.strip()
        if not raw:
            continue
        folder = "/" + "/".join(p for p in raw.split("/") if p)
        parts = folder.split("/")[1:]
        if (not raw.startswith("/") or folder == "/" or ".." in parts or "." in parts
                or any(ord(c) < 32 for c in folder)):
            raise BackupError("backup_bad_folder", folder=raw)
        if folder not in folders:
            folders.append(folder)
    if not folders:
        raise BackupError("backup_bad_folder", folder=text)
    return folders


# ---------------------------------------------------------------- manifest

def _sha256(path):
    h = hashlib.sha256()
    if os.path.islink(path):
        h.update(("symlink:" + os.readlink(path)).encode("utf-8", "surrogateescape"))
    else:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def compute_manifest(root):
    """{relative path: sha256} for every file under root except the manifest itself."""
    result = {}
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(base, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel != MANIFEST:
                result[rel] = _sha256(full)
    return result


def _esc(path):
    return path.replace("\\", "\\\\").replace("\n", "\\n")


def _unesc(path):
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) == "n" else m.group(1), path)


def write_manifest(root):
    entries = compute_manifest(root)
    lines = []
    for rel in sorted(entries):
        esc = _esc(rel)
        lines.append("%s%s  %s\n" % ("\\" if esc != rel else "", entries[rel], esc))
    with open(os.path.join(root, MANIFEST), "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write("".join(lines))
    return len(entries)


def read_manifest(root):
    path = os.path.join(root, MANIFEST)
    if not os.path.isfile(path):
        raise BackupError("backup_no_manifest", path=root)
    entries = {}
    with open(path, encoding="utf-8", errors="surrogateescape") as fh:
        for line in fh.read().split("\n"):
            if not line:
                continue
            escaped = line.startswith("\\")
            digest, _, rel = (line[1:] if escaped else line).partition("  ")
            entries[_unesc(rel) if escaped else rel] = digest
    return entries


def verify_dir(root):
    expected = read_manifest(root)
    actual = compute_manifest(root)
    return {
        "changed": sorted(p for p in expected if p in actual and actual[p] != expected[p]),
        "missing": sorted(p for p in expected if p not in actual),
        "extra": sorted(p for p in actual if p not in expected),
        "count": len(expected),
    }


# ---------------------------------------------------------------- create

def _confirm(args, ctx, device):
    lang, out = ctx["lang"], ctx["out"]
    flag, typed = getattr(args, "yes_i_own_this_device", False), getattr(args, "device_confirm", None)
    if flag or typed is not None:
        if not flag or typed is None:
            raise BackupError("backup_flags_incomplete", code=2)
        mode = "flags"
    else:
        try:
            typed = ctx["input"](t(lang, "backup_prompt"))
        except (EOFError, KeyboardInterrupt):
            typed = ""
        mode = "typed"
    if not confirmation_ok(typed, device["name"], device["id"]):
        raise BackupError("backup_refused", code=2)
    out(t(lang, "backup_confirmed"))
    return mode


def _tool_versions(runner, device):
    versions = {"lmb": __version__, "python": sys.version.split()[0]}
    if device["platform"] == "android":
        try:
            res = runner.run("adb", ["version"])
            versions["adb"] = (res.stdout.strip().splitlines() or [""])[0]
        except Exception:  # version info is best effort only
            versions["adb"] = "unknown"
    return versions


def _write_consent(dest, data):
    with open(os.path.join(dest, CONSENT), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")


def create(args, ctx, device):
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    android = device["platform"] == "android"
    if android and device["state"] != "device":
        raise BackupError("backup_device_not_ready", state=device["state"])
    folders = parse_folders(args.folders) if android else []
    dest = os.path.abspath(os.path.expanduser(args.dest)) if args.dest else default_dest(device)
    if os.path.lexists(dest):
        raise BackupError("backup_dest_exists", dest=dest)

    # 1. Consent: say what will be copied and where, then require confirmation.
    out(t(lang, "backup_plan_title"))
    out(t(lang, "backup_plan_device", name=device["name"], id=redact.mask_id(device["id"]),
          platform=device["platform"]))
    if android:
        out(t(lang, "backup_plan_android", folders=", ".join(folders)))
        out(t(lang, "backup_android_note"))
    else:
        out(t(lang, "backup_plan_ios"))
    out(t(lang, "backup_plan_dest", dest=dest))
    mode = _confirm(args, ctx, device)

    # 2. Nothing is overwritten: the directory must be new.
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    os.mkdir(dest)
    consent = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "device_id_masked": redact.mask_id(device["id"]),
        "platform": device["platform"],
        "consent": mode,
        "scope": ({"type": "android-folders", "folders": folders} if android
                  else {"type": "ios-full-backup"}),
        "destination": dest,
        "uploaded": False,
        "tool_versions": _tool_versions(runner, device),
        "failed_folders": [],
    }
    _write_consent(dest, consent)

    # 3. Copy.
    failed = []
    if android:
        files = os.path.join(dest, "files")
        for folder in folders:
            local_parent = os.path.join(files, *folder.split("/")[1:-1])
            os.makedirs(local_parent, exist_ok=True)
            res = runner.run("adb", ["-s", device["id"], "pull", folder, local_parent],
                             timeout=PULL_TIMEOUT)
            if not res.ok:
                failed.append(folder)
                ctx["err"](t(lang, "backup_folder_failed", folder=folder))
    else:
        ios_dir = os.path.join(dest, "ios-backup")
        os.mkdir(ios_dir)
        # The tool's own password prompt (if any) goes straight to the terminal.
        res = runner.run_interactive("idevicebackup2", ["-u", device["id"], "backup", ios_dir])
        if not res.ok:
            failed.append("ios-backup")
            ctx["err"](t(lang, "backup_ios_failed", code=res.returncode))
    consent["failed_folders"] = failed
    _write_consent(dest, consent)
    count = write_manifest(dest)
    out(t(lang, "backup_done", dest=dest, count=count))
    return 1 if failed else 0


# ---------------------------------------------------------------- list / verify / restore-plan

def list_backups(args, ctx):
    lang, out = ctx["lang"], ctx["out"]
    root = os.path.abspath(os.path.expanduser(args.dest)) if args.dest else default_root()
    rows = []
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            if not os.path.isfile(os.path.join(path, MANIFEST)):
                continue
            info = {}
            try:
                with open(os.path.join(path, CONSENT), encoding="utf-8") as fh:
                    info = json.load(fh)
            except (OSError, ValueError):
                pass
            rows.append({"name": name, "path": path, "created": info.get("created_utc", ""),
                         "platform": info.get("platform", ""),
                         "device": info.get("device_id_masked", "")})
    if args.json:
        out(json.dumps({"root": root, "backups": rows}, indent=2, sort_keys=True))
    elif rows:
        from .cli import _format_table
        headers = [t(lang, k) for k in ("col_backup", "col_created", "col_platform", "col_device")]
        out(_format_table([[r["name"], r["created"], r["platform"], r["device"]] for r in rows], headers))
    else:
        out(t(lang, "backup_list_none", root=root))
    return 0


def verify(args, ctx):
    lang, out = ctx["lang"], ctx["out"]
    root = os.path.abspath(os.path.expanduser(args.path))
    res = verify_dir(root)
    bad = bool(res["changed"] or res["missing"] or res["extra"])
    if args.json:
        res["ok"] = not bad
        out(json.dumps(res, indent=2, sort_keys=True))
        return 1 if bad else 0
    if not bad:
        out(t(lang, "backup_verify_ok", count=res["count"]))
        return 0
    out(t(lang, "backup_verify_bad", changed=len(res["changed"]), missing=len(res["missing"]),
          extra=len(res["extra"])))
    for kind in ("changed", "missing", "extra"):
        for path in res[kind]:
            out(t(lang, "backup_verify_" + kind, path=path))
    return 1


def restore_plan(args, ctx):
    """Prints manual steps only. Never uses the runner."""
    lang, out = ctx["lang"], ctx["out"]
    platform = None
    if args.path:
        try:
            with open(os.path.join(os.path.expanduser(args.path), CONSENT), encoding="utf-8") as fh:
                platform = json.load(fh).get("platform")
        except (OSError, ValueError):
            raise BackupError("backup_no_manifest", path=args.path)
    out(t(lang, "backup_restore_title"))
    out(t(lang, "backup_restore_risks"))
    if platform in (None, "android"):
        out(t(lang, "backup_restore_android"))
    if platform in (None, "ios"):
        out(t(lang, "backup_restore_ios"))
    out(t(lang, "backup_restore_never"))
    return 0
