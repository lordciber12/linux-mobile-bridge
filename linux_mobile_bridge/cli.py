"""Command line interface: doctor, devices, info, report, backup, files, logs, recover, gui."""

import argparse
import json
import os
import shutil
import sys

from . import __version__, backup, files, logs, parsers, recover, redact
from .i18n import LANGUAGES, t
from .runner import FakeRunner, NotAllowlisted, Runner, RunnerError, ToolMissing  # noqa: F401
from .safety import SafetyError, confirmation_ok

TOOLS = ["adb", "fastboot", "idevice_id", "ideviceinfo", "idevicename"]

# Package names per distribution family (Debian/Ubuntu, Fedora, Arch).
PACKAGES = {
    "adb": {"Debian/Ubuntu": "adb", "Fedora": "android-tools", "Arch": "android-tools"},
    "fastboot": {"Debian/Ubuntu": "fastboot", "Fedora": "android-tools", "Arch": "android-tools"},
    "libimobiledevice": {"Debian/Ubuntu": "libimobiledevice-utils",
                         "Fedora": "libimobiledevice-utils", "Arch": "libimobiledevice"},
}
_TOOL_PACKAGE = {"adb": "adb", "fastboot": "fastboot", "idevice_id": "libimobiledevice",
                 "ideviceinfo": "libimobiledevice", "idevicename": "libimobiledevice"}

DEMO_DEVICES = [
    {"id": "FAKE-ANDROID-0001", "platform": "android", "name": "FAKE Android (demo)",
     "model": "FAKE-Phone", "state": "device"},
    {"id": "FAKE-IPHONE-0002", "platform": "ios", "name": "FAKE iPhone (demo)",
     "model": "FAKE-iPhone", "state": "paired"},
]

_ANDROID_FIELDS = {
    "ro.product.manufacturer": "manufacturer", "ro.product.model": "model",
    "ro.product.brand": "brand", "ro.build.version.release": "android_version",
    "ro.build.version.sdk": "sdk", "ro.build.id": "build_id",
    "ro.product.cpu.abi": "cpu_abi", "ro.serialno": "serial",
}
_IOS_FIELDS = ["DeviceName", "ProductType", "ProductVersion", "BuildVersion",
               "DeviceClass", "CPUArchitecture", "HardwareModel", "SerialNumber",
               "UniqueDeviceID"]


class CliError(Exception):
    def __init__(self, key, code=1, **kw):
        Exception.__init__(self, key)
        self.key, self.code, self.kw = key, code, kw


def default_lang():
    return "es" if os.environ.get("LANG", "").lower().startswith("es") else "en"


def collect_devices(runner):
    """Return (devices, missing_tools) using adb and libimobiledevice."""
    devices, missing = [], []
    try:
        res = runner.run("adb", ["devices", "-l"])
        for d in parsers.parse_adb_devices(res.stdout):
            devices.append({"id": d["id"], "platform": "android",
                            "name": d["model"] or d["device"] or d["id"],
                            "model": d["model"] or "", "state": d["state"]})
    except ToolMissing:
        missing.append("adb")
    try:
        res = runner.run("idevice_id", ["-l"])
        for udid in parsers.parse_idevice_id(res.stdout):
            name = ""
            try:
                r = runner.run("idevicename", ["-u", udid])
                name = r.stdout.strip() if r.ok else ""
            except ToolMissing:
                pass
            devices.append({"id": udid, "platform": "ios", "name": name or "iPhone",
                            "model": "", "state": "paired"})
    except ToolMissing:
        missing.append("idevice_id")
    return devices, missing


def find_device(devices, query):
    q = query.lower()
    exact = [d for d in devices if q in (d["id"].lower(), d["name"].lower(), d["model"].lower())]
    found = exact or ([d for d in devices if len(q) >= 4 and d["id"].lower().endswith(q)])
    if not found:
        raise CliError("device_not_found", device=query)
    if len(found) > 1:
        raise CliError("device_ambiguous", device=query)
    return found[0]


def gather_info(runner, device):
    """Read-only facts about one device."""
    data = {"platform": device["platform"], "id": device["id"], "state": device["state"]}
    if device["platform"] == "android":
        props = parsers.parse_getprop(runner.run("adb", ["-s", device["id"], "shell", "getprop"]).stdout)
        for prop, label in _ANDROID_FIELDS.items():
            if prop in props:
                data[label] = props[prop]
        batt = runner.run("adb", ["-s", device["id"], "shell", "dumpsys", "battery"])
        data["battery"] = parsers.parse_battery(batt.stdout)
    else:
        res = runner.run("ideviceinfo", ["-u", device["id"], "-x"])
        plist = parsers.parse_ideviceinfo(res.stdout)
        for key in _IOS_FIELDS:
            if key in plist:
                data[key] = plist[key]
    return data


def _mask_info(data):
    out = dict(data)
    for key in list(out):
        if key in ("id", "serial", "SerialNumber", "UniqueDeviceID"):
            out[key] = redact.mask_id(out[key])
    return out


def _format_table(rows, headers):
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows)]
    lines = ["  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip() for r in [headers] + rows]
    return "\n".join(lines)


def _format_info(data, indent=""):
    lines = []
    for k, v in data.items():
        if isinstance(v, dict):
            lines.append("%s%s:" % (indent, k))
            lines.append(_format_info(v, indent + "  "))
        else:
            lines.append("%s%s: %s" % (indent, k, v))
    return "\n".join(lines)


def cmd_doctor(args, ctx):
    lang, out = ctx["lang"], ctx["out"]
    which = ctx["which"]
    result = {name: bool(which(name)) for name in TOOLS}
    missing_pkgs = sorted({_TOOL_PACKAGE[n] for n, ok in result.items() if not ok})
    if args.json:
        out(json.dumps({"tools": result, "missing_packages": {
            p: PACKAGES[p] for p in missing_pkgs}}, indent=2, sort_keys=True))
        return 0
    out(t(lang, "doctor_title"))
    for name, ok in result.items():
        out("  %-12s %s" % (name, t(lang, "doctor_found" if ok else "doctor_missing")))
    if not missing_pkgs:
        out(t(lang, "doctor_all_ok"))
    for distro in ("Debian/Ubuntu", "Fedora", "Arch"):
        if missing_pkgs:
            pk = sorted({PACKAGES[p][distro] for p in missing_pkgs})
            out(t(lang, "doctor_install", distro=distro, packages=" ".join(pk)))
    return 0


def cmd_devices(args, ctx):
    lang, out = ctx["lang"], ctx["out"]
    if args.demo:
        devices, missing = [dict(d) for d in DEMO_DEVICES], []
    else:
        devices, missing = collect_devices(ctx["runner"])
    shown = []
    for d in devices:
        d = dict(d)
        if not args.show_ids:
            d["id"] = redact.mask_id(d["id"])
        shown.append(d)
    if args.json:
        out(json.dumps({"demo": bool(args.demo), "devices": shown}, indent=2, sort_keys=True))
        return 0
    if args.demo:
        out(t(lang, "demo_banner"))
    if shown:
        headers = [t(lang, k) for k in ("col_id", "col_platform", "col_name", "col_state")]
        out(_format_table([[d["id"], d["platform"], d["name"], d["state"]] for d in shown], headers))
    else:
        out(t(lang, "no_devices"))
    for tool in missing:
        ctx["err"](t(lang, "tool_missing", tool=tool))
    return 0 if (shown or len(missing) < 2) else 1


def _resolve(args, ctx):
    devices, missing = collect_devices(ctx["runner"])
    if len(missing) == 2 and not devices:
        raise CliError("no_tools")
    return find_device(devices, args.device)


def cmd_info(args, ctx):
    device = _resolve(args, ctx)
    data = gather_info(ctx["runner"], device)
    if not args.show_ids:
        data = _mask_info(data)
    ctx["out"](json.dumps(data, indent=2, sort_keys=True, default=str) if args.json
               else _format_info(data))
    return 0


def cmd_report(args, ctx):
    lang, out = ctx["lang"], ctx["out"]
    device = _resolve(args, ctx)
    data = gather_info(ctx["runner"], device)
    if not args.unredacted:
        known = [device["id"], data.get("serial"), data.get("SerialNumber")]
        data = redact.redact_data(data, [k for k in known if k])
        data["id"] = redact.mask_id(device["id"])
    report = {"tool": "linux-mobile-bridge " + __version__, "redacted": not args.unredacted,
              "device": data}
    if args.json:
        out(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    out(t(lang, "report_title") + " - v" + __version__)
    out(t(lang, "report_unredacted" if args.unredacted else "report_redacted"))
    out(_format_info(data))
    return 0


def confirm_device_change(args, ctx, device):
    """Typed confirmation for a DEVICE_CHANGE (the effect has already been printed).

    Accepts the device name or the last 4 characters of its id, typed at the prompt or given
    with --yes-i-own-this-device plus --device-confirm. Returns the typed text."""
    flag, typed = getattr(args, "yes_i_own_this_device", False), getattr(args, "device_confirm", None)
    if flag or typed is not None:
        if not flag or typed is None:
            raise CliError("change_flags_incomplete", code=2)
    else:
        try:
            typed = ctx["input"](t(ctx["lang"], "change_prompt"))
        except (EOFError, KeyboardInterrupt):
            typed = ""
    if not confirmation_ok(typed, device["name"], device["id"]):
        raise CliError("change_refused", code=2)
    ctx["out"](t(ctx["lang"], "change_confirmed"))
    return typed


def cmd_files(args, ctx):
    sub = getattr(args, "files_cmd", None)
    handler = {"ls": files.ls, "pull": files.pull, "push": files.push}.get(sub)
    if handler is None:
        ctx["files_parser"].print_help()
        return 2
    return handler(args, ctx, _resolve(args, ctx))


def cmd_logs(args, ctx):
    device = _resolve(args, ctx)
    if args.crash_reports is not None:
        return logs.crash_reports(args, ctx, device)
    return logs.save_logs(args, ctx, device)


def cmd_recover(args, ctx):
    sub = getattr(args, "recover_cmd", None)
    if sub == "reboot":
        return recover.reboot(args, ctx, _resolve(args, ctx))
    if sub == "exit-recovery":
        return recover.exit_recovery(args, ctx)
    return recover.cmd_recover(args, ctx)


def cmd_backup(args, ctx):
    sub = getattr(args, "backup_cmd", None)
    if sub == "create":
        return backup.create(args, ctx, _resolve(args, ctx))
    if sub == "list":
        return backup.list_backups(args, ctx)
    if sub == "verify":
        return backup.verify(args, ctx)
    if sub == "restore-plan":
        return backup.restore_plan(args, ctx)
    ctx["backup_parser"].print_help()
    return 2


def cmd_gui(args, ctx):
    from . import gui   # the only module that listens on a socket
    return gui.run(args, ctx)


def _positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive number")
    return value


def _add_confirm(parser):
    parser.add_argument("--yes-i-own-this-device", action="store_true", dest="yes_i_own_this_device",
                        help="non-interactive confirmation; needs --device-confirm")
    parser.add_argument("--device-confirm", metavar="LAST4", help="last 4 characters of the device id (or its name)")


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--lang", choices=LANGUAGES, default=argparse.SUPPRESS)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    p = argparse.ArgumentParser(prog="lmb", parents=[common],
                                description="Linux Mobile Bridge: safe CLI for your own devices.")
    p.add_argument("--version", action="version", version="lmb " + __version__)
    sub = p.add_subparsers(dest="command")
    sub.add_parser("doctor", parents=[common], help="check which tools are installed")
    d = sub.add_parser("devices", parents=[common], help="list connected devices")
    d.add_argument("--demo", action="store_true", help="show clearly labelled FAKE devices")
    d.add_argument("--show-ids", action="store_true", help="do not mask device ids")
    i = sub.add_parser("info", parents=[common], help="read-only information about a device")
    i.add_argument("device")
    i.add_argument("--show-ids", action="store_true", help="do not mask device ids")
    r = sub.add_parser("report", parents=[common], help="shareable report (redacted by default)")
    r.add_argument("device")
    r.add_argument("--unredacted", action="store_true", help="include identifiers (do not share)")
    b = sub.add_parser("backup", parents=[common], help="local backups (create, list, verify, restore-plan)")
    bsub = b.add_subparsers(dest="backup_cmd")
    c = bsub.add_parser("create", parents=[common], help="copy device data to this computer (asks for consent)")
    c.add_argument("device")
    c.add_argument("--dest", help="backup directory to create (must not exist)")
    c.add_argument("--folders", default=backup.DEFAULT_FOLDERS,
                   help="Android only: comma separated device folders (default: %(default)s)")
    c.add_argument("--yes-i-own-this-device", action="store_true", dest="yes_i_own_this_device",
                   help="non-interactive consent; needs --device-confirm")
    c.add_argument("--device-confirm", metavar="LAST4", help="last 4 characters of the device id (or its name)")
    bl = bsub.add_parser("list", parents=[common], help="list backups")
    bl.add_argument("--dest", help="root directory holding backups (default: ~/LinuxMobileBridge/backups)")
    bv = bsub.add_parser("verify", parents=[common], help="check a backup against its manifest")
    bv.add_argument("path")
    br = bsub.add_parser("restore-plan", parents=[common], help="print manual restore steps and risks (runs nothing)")
    br.add_argument("path", nargs="?")
    p.set_defaults(backup_parser=b)
    f = sub.add_parser("files", parents=[common], help="list, pull and push files (iOS: read-only Media area)")
    fsub = f.add_subparsers(dest="files_cmd")
    fl = fsub.add_parser("ls", parents=[common], help="list a device folder")
    fl.add_argument("device")
    fl.add_argument("path")
    fp = fsub.add_parser("pull", parents=[common], help="copy a device file/folder to a local folder (never overwrites)")
    fp.add_argument("device")
    fp.add_argument("remote")
    fp.add_argument("local_dir")
    fh = fsub.add_parser("push", parents=[common], help="Android only: copy a local file to the device (asks for confirmation)")
    fh.add_argument("device")
    fh.add_argument("local")
    fh.add_argument("remote")
    fh.add_argument("--overwrite", action="store_true", help="replace the file if it already exists on the device")
    _add_confirm(fh)
    p.set_defaults(files_parser=f)
    lg = sub.add_parser("logs", parents=[common], help="save device logs to a new local file")
    lg.add_argument("device")
    lg.add_argument("--seconds", type=_positive, help="stream for this many seconds (Android default: dump; iOS default: %d)" % logs.IOS_DEFAULT_SECONDS)
    lg.add_argument("--max-lines", type=_positive, default=logs.DEFAULT_MAX_LINES, help="stop after this many lines (default: %(default)s)")
    lg.add_argument("--out", help="log file to create (must not exist)")
    lg.add_argument("--redact", action="store_true", help="hide ids, IMEI, MAC, phone numbers and SSIDs in the saved text")
    lg.add_argument("--crash-reports", nargs="?", const="", default=None, metavar="DIR",
                    help="iOS: copy crash reports to a new folder (asks for confirmation)")
    _add_confirm(lg)
    rc = sub.add_parser("recover", parents=[common], help="connection problems: checklist, reboot, exit recovery mode")
    rc.add_argument("--restart-adb", action="store_true", help="run adb kill-server, then adb start-server")
    rsub = rc.add_subparsers(dest="recover_cmd")
    rb = rsub.add_parser("reboot", parents=[common], help="Android: restart the device (asks for confirmation)")
    rb.add_argument("device")
    rb.add_argument("--to", choices=("recovery", "bootloader"), help="restart into this mode instead of normally")
    _add_confirm(rb)
    rx = rsub.add_parser("exit-recovery", parents=[common], help="iOS: leave recovery mode (asks for confirmation)")
    _add_confirm(rx)
    g = sub.add_parser("gui", parents=[common], help="local web interface (127.0.0.1 only)")
    g.add_argument("--demo", action="store_true", help="use clearly labelled FAKE devices")
    g.add_argument("--no-browser", action="store_true", help="only print the address, do not open a browser")
    return p


def main(argv=None, runner=None, out=None, err=None, which=None, input_fn=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.json = getattr(args, "json", False)
    lang = getattr(args, "lang", None) or default_lang()
    ctx = {
        "lang": lang,
        "runner": runner or Runner(),
        "out": out or print,
        "err": err or (lambda m: print(m, file=sys.stderr)),
        "which": which or shutil.which,
        "input": input_fn or input,
        "backup_parser": getattr(args, "backup_parser", None),
        "files_parser": getattr(args, "files_parser", None),
    }
    handlers = {"doctor": cmd_doctor, "devices": cmd_devices, "info": cmd_info, "report": cmd_report,
                "backup": cmd_backup, "files": cmd_files, "logs": cmd_logs, "recover": cmd_recover,
                "gui": cmd_gui}
    if args.command not in handlers:
        parser.print_help()
        return 2
    try:
        return handlers[args.command](args, ctx)
    except (CliError, backup.BackupError) as e:
        ctx["err"](t(lang, e.key, **e.kw))
        return e.code
    except SafetyError as e:
        ctx["err"](str(e))
        return 2
    except ToolMissing as e:
        ctx["err"](t(lang, "tool_missing", tool=str(e)))
        return 1
    except RunnerError as e:
        ctx["err"](t(lang, "command_failed", tool=str(e)))
        return 1


if __name__ == "__main__":
    sys.exit(main())
