"""``lmb recover``: guided checklists for connection problems, plus reboot / exit-recovery.

Reboot and exit-recovery are DEVICE_CHANGE (typed confirmation, effect described first).
There is no erase, wipe, factory reset, flash, sideload, restore or unlock code path here.
"""

import json
import re

from . import parsers, redact
from .i18n import t
from .runner import RunnerError, ToolMissing

_KV = re.compile(r"^\s*([A-Za-z_ ]+?)\s*:\s*(.*?)\s*$")


def _error(key, code=1, **kw):
    from .cli import CliError
    return CliError(key, code=code, **kw)


def parse_irecovery(text):
    """Parse ``irecovery -q`` (KEY: value lines) into a dict with upper-case keys."""
    info = {}
    for line in text.splitlines():
        m = _KV.match(line)
        if m:
            info[m.group(1).upper()] = m.group(2)
    return info


def _ios_mode(info):
    mode = info.get("MODE", "").lower()
    if "dfu" in mode:
        return "dfu"
    if "recovery" in mode:
        return "recovery"
    return mode or None


def query_irecovery(runner):
    """Return the parsed ``irecovery -q`` output, or None when nothing/no tool."""
    try:
        res = runner.run("irecovery", ["-q"])
    except (ToolMissing, RunnerError):
        return None
    info = parse_irecovery(res.stdout) if res.ok else {}
    return info if _ios_mode(info) else None


def detect(runner):
    """Return (found, missing_tools); found = [{platform, id, state}]."""
    found, missing = [], []
    try:
        for d in parsers.parse_adb_devices(runner.run("adb", ["devices", "-l"]).stdout):
            found.append({"platform": "android", "id": d["id"], "state": d["state"]})
    except ToolMissing:
        missing.append("adb")
    try:
        for line in runner.run("fastboot", ["devices"]).stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "fastboot":
                found.append({"platform": "android", "id": parts[0], "state": "fastboot"})
    except ToolMissing:
        missing.append("fastboot")
    info = query_irecovery(runner)
    if info:
        found.append({"platform": "ios", "id": info.get("ECID", "") or "unknown", "state": _ios_mode(info)})
    return found, missing


def _checklist_key(item):
    state = item["state"]
    if state in ("unauthorized", "offline", "fastboot", "dfu"):
        return "recover_" + state
    if state == "recovery":
        return "recover_recovery_" + item["platform"]
    return None


def cmd_recover(args, ctx):
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    if args.restart_adb:
        out(t(lang, "recover_restarting"))
        for sub in ("kill-server", "start-server"):
            res = runner.run("adb", [sub])
            if not res.ok:
                ctx["err"](t(lang, "recover_restart_failed", code=res.returncode))
                return 1
        out(t(lang, "recover_restarted"))
    found, missing = detect(runner)
    if args.json:
        out(json.dumps({"devices": [dict(d, id=redact.mask_id(d["id"])) for d in found]},
                       indent=2, sort_keys=True))
        return 0
    out(t(lang, "recover_title"))
    if not found:
        out(t(lang, "recover_none"))
    shown = set()
    for item in found:
        out(t(lang, "recover_detected", platform=item["platform"], id=redact.mask_id(item["id"]),
              state=item["state"]))
        key = _checklist_key(item)
        if key is None:
            out(t(lang, "recover_ok"))
        elif key not in shown:
            shown.add(key)
            out(t(lang, key))
    out(t(lang, "recover_checklist"))
    for tool in missing:
        ctx["err"](t(lang, "tool_missing", tool=tool))
    return 0


def reboot(args, ctx, device):
    from .cli import confirm_device_change
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    if device["platform"] != "android":
        raise _error("reboot_ios_unsupported", code=2)
    if device["state"] not in ("device", "recovery"):
        raise _error("device_not_ready", state=device["state"])
    target = args.to
    out(t(lang, "change_device", name=device["name"], id=redact.mask_id(device["id"]),
          platform=device["platform"]))
    out(t(lang, "reboot_effect_" + (target or "normal")))
    typed = confirm_device_change(args, ctx, device)
    cmd = ["-s", device["id"], "reboot"] + ([target] if target else [])
    res = runner.run_change("adb", cmd, typed, device["name"], device["id"])
    if not res.ok:
        from .files import _fail
        return _fail(ctx, res)
    out(t(lang, "reboot_done"))
    return 0


def exit_recovery(args, ctx):
    from .cli import confirm_device_change
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    info = query_irecovery(runner)
    if info is None:
        raise _error("exit_recovery_none")
    mode = _ios_mode(info)
    if mode == "dfu":
        raise _error("exit_recovery_dfu")
    if mode != "recovery":
        raise _error("exit_recovery_not_recovery", mode=mode)
    device = {"platform": "ios", "id": info.get("ECID", ""), "name": info.get("PRODUCT") or "iPhone",
              "state": "recovery"}
    out(t(lang, "change_device", name=device["name"], id=redact.mask_id(device["id"]),
          platform=device["platform"]))
    out(t(lang, "exit_recovery_effect"))
    typed = confirm_device_change(args, ctx, device)
    res = runner.run_change("irecovery", ["-n"], typed, device["name"], device["id"])
    if not res.ok:
        from .files import _fail
        return _fail(ctx, res)
    out(t(lang, "exit_recovery_done"))
    return 0
