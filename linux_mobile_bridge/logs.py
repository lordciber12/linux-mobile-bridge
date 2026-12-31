"""``lmb logs``: save device logs to a new local file, and copy iOS crash reports.

Logs are read-only on the device and never uploaded. An existing file is never overwritten.
"""

import datetime
import os

from . import redact
from .i18n import t

DEFAULT_MAX_LINES = 10000
DUMP_SECONDS = 120          # ceiling for ``adb logcat -d`` (it ends by itself)
IOS_DEFAULT_SECONDS = 10    # idevicesyslog never ends by itself


def _error(key, code=1, **kw):
    from .cli import CliError
    return CliError(key, code=code, **kw)


def _stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _root(name):
    return os.path.join(os.path.expanduser("~"), "LinuxMobileBridge", name)


def _safe(device):
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in redact.mask_id(device["id"]).replace("*", "x"))


def _write_new(path, text):
    """Create ``path`` (mode 0600) and fail if it exists: never overwrites."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", errors="replace") as fh:
        fh.write(text)


def save_logs(args, ctx, device):
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    android = device["platform"] == "android"
    if android and device["state"] != "device":
        raise _error("device_not_ready", state=device["state"])
    dest = (os.path.abspath(os.path.expanduser(args.out)) if args.out else
            os.path.join(_root("logs"), "%s-%s-%s.log" % (_safe(device), device["platform"], _stamp())))
    if os.path.lexists(dest):
        raise _error("logs_exists", path=dest)
    max_lines = args.max_lines
    if android:
        if args.seconds is None:   # dump what the device already holds, then stop
            cmd, seconds = ["-s", device["id"], "logcat", "-d"], DUMP_SECONDS
        else:                      # live stream, stopped by the time limit
            cmd, seconds = ["-s", device["id"], "logcat"], args.seconds
        lines, reason, rc = runner.stream("adb", cmd, seconds, max_lines)
    else:
        lines, reason, rc = runner.stream("idevicesyslog", ["-u", device["id"]],
                                          args.seconds or IOS_DEFAULT_SECONDS, max_lines)
    if not lines:
        ctx["err"](t(lang, "logs_empty"))
        return 1
    text = "\n".join(lines) + "\n"
    if args.redact:
        text = redact.redact_text(text, [device["id"]])
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        _write_new(dest, text)
    except FileExistsError:
        raise _error("logs_exists", path=dest)
    out(t(lang, "logs_saved", count=len(lines), path=dest, reason=t(lang, "logs_reason_" + reason)))
    out(t(lang, "logs_redacted" if args.redact else "logs_unredacted"))
    return 0


def crash_reports(args, ctx, device):
    """iOS crash reports via idevicecrashreport, never with -k. Needs typed confirmation
    because the tool itself removes the reports from the device after copying them."""
    from .cli import confirm_device_change
    lang, out, runner = ctx["lang"], ctx["out"], ctx["runner"]
    if device["platform"] != "ios":
        raise _error("logs_crash_ios_only")
    dest = (os.path.abspath(os.path.expanduser(args.crash_reports)) if args.crash_reports else
            os.path.join(_root("crash-reports"), "%s-%s" % (_safe(device), _stamp())))
    if os.path.lexists(dest):
        raise _error("logs_crash_dest_exists", dest=dest)
    out(t(lang, "change_device", name=device["name"], id=redact.mask_id(device["id"]),
          platform=device["platform"]))
    out(t(lang, "logs_crash_plan", dest=dest))
    typed = confirm_device_change(args, ctx, device)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    os.mkdir(dest)
    res = runner.run_change("idevicecrashreport", ["-u", device["id"], dest], typed,
                            device["name"], device["id"], timeout=1800)
    if not res.ok:
        from .files import _fail
        return _fail(ctx, res)
    out(t(lang, "logs_crash_done", dest=dest))
    return 0
