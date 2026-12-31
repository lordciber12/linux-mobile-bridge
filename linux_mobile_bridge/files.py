"""``lmb files``: list, pull and push files.

Android uses ``adb``. iPhone/iPad is read-only and limited to the Media (AFC) area through
``afcclient`` (found at runtime). No code path here deletes anything on a device.
"""

import os

from . import redact
from .i18n import t
from .runner import remote_path_ok, safe_device_path


def _error(key, code=1, **kw):
    from .cli import CliError
    return CliError(key, code=code, **kw)


def _need_ready(device):
    if device["platform"] == "android" and device["state"] != "device":
        raise _error("device_not_ready", state=device["state"])


def _need_afcclient(ctx):
    if not ctx["which"]("afcclient"):
        raise _error("files_ios_no_afcclient")


def _detail(res):
    lines = (res.stderr or res.stdout or "").strip().splitlines()
    return lines[-1] if lines else "-"


def _fail(ctx, res):
    ctx["err"](t(ctx["lang"], "files_failed", code=res.returncode, detail=_detail(res)))
    return 1


def ls(args, ctx, device):
    runner, out = ctx["runner"], ctx["out"]
    _need_ready(device)
    if device["platform"] == "android":
        if not safe_device_path(args.path):
            raise _error("files_bad_remote_android", path=args.path)
        res = runner.run("adb", ["-s", device["id"], "shell", "ls", "-la", args.path])
    else:
        if not remote_path_ok(args.path):
            raise _error("files_bad_remote", path=args.path)
        _need_afcclient(ctx)
        out(t(ctx["lang"], "files_ios_scope"))
        res = runner.run("afcclient", ["-u", device["id"], "ls", args.path])
    if not res.ok:
        return _fail(ctx, res)
    out(res.stdout.rstrip("\n"))
    return 0


def pull(args, ctx, device):
    runner, out, lang = ctx["runner"], ctx["out"], ctx["lang"]
    _need_ready(device)
    remote = args.remote
    if not remote_path_ok(remote):
        raise _error("files_bad_remote", path=remote)
    base = os.path.basename(remote.rstrip("/"))
    if not base:
        raise _error("files_bad_remote", path=remote)
    local_dir = os.path.abspath(os.path.expanduser(args.local_dir))
    target = os.path.join(local_dir, base)
    # Nothing on this computer is ever overwritten: the target must not exist yet.
    if os.path.lexists(target):
        raise _error("files_pull_exists", path=target)
    if device["platform"] == "ios":
        _need_afcclient(ctx)
        out(t(lang, "files_ios_scope"))
    os.makedirs(local_dir, exist_ok=True)
    if device["platform"] == "android":
        res = runner.run("adb", ["-s", device["id"], "pull", remote, local_dir], timeout=6 * 3600)
    else:
        res = runner.run("afcclient", ["-u", device["id"], "get", remote, target], timeout=6 * 3600)
    if not res.ok:
        return _fail(ctx, res)
    out(t(lang, "files_pull_done", path=target))
    return 0


def _remote_state(runner, serial, path):
    """'missing' | 'file' | 'dir' | 'unknown' for a device path (read-only)."""
    res = runner.run("adb", ["-s", serial, "shell", "ls", "-ld", path])
    text = res.stdout + res.stderr
    if "No such file" in text:
        return "missing"
    if res.ok and text.strip():
        return "dir" if text.lstrip().startswith("d") else "file"
    return "unknown"


def push(args, ctx, device):
    from .cli import confirm_device_change
    runner, out, lang = ctx["runner"], ctx["out"], ctx["lang"]
    if device["platform"] != "android":
        raise _error("files_ios_readonly", code=2)
    _need_ready(device)
    local = os.path.abspath(os.path.expanduser(args.local))
    if not os.path.isfile(local):
        raise _error("files_push_local_bad", path=local)
    remote = args.remote
    if not safe_device_path(remote) or remote == "/":
        raise _error("files_bad_remote_android", path=remote)
    final, state = remote, _remote_state(runner, device["id"], remote)
    if state == "dir":
        final = remote.rstrip("/") + "/" + os.path.basename(local)
        if not safe_device_path(final):
            raise _error("files_bad_remote_android", path=final)
        state = _remote_state(runner, device["id"], final)
    elif state == "missing" and remote.endswith("/"):
        raise _error("files_bad_remote", path=remote)
    if state == "dir":
        raise _error("files_push_is_dir", code=2, path=final)
    if state == "unknown":
        raise _error("files_push_unknown", code=2, path=final)
    if state == "file" and not args.overwrite:
        raise _error("files_push_exists", code=2, path=final)
    out(t(lang, "change_device", name=device["name"], id=redact.mask_id(device["id"]),
          platform=device["platform"]))
    out(t(lang, "files_push_plan_replace" if state == "file" else "files_push_plan_new",
          local=local, remote=final))
    typed = confirm_device_change(args, ctx, device)
    res = runner.run_change("adb", ["-s", device["id"], "push", local, final], typed,
                            device["name"], device["id"], timeout=6 * 3600)
    if not res.ok:
        return _fail(ctx, res)
    out(t(lang, "files_push_done", remote=final))
    return 0
