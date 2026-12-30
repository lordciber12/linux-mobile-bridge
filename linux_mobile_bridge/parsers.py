"""Parsers for the output of adb and libimobiledevice tools."""

import plistlib
import re

_KV = re.compile(r"(\w+):(\S+)")


def parse_adb_devices(text):
    """Parse ``adb devices -l`` into a list of dicts."""
    devices = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("*") or line.startswith("List of devices"):
            continue
        parts = line.split(None, 2)
        if len(parts) < 2:
            continue
        dev = {"id": parts[0], "state": parts[1], "model": None, "product": None,
               "device": None, "transport_id": None}
        for key, val in _KV.findall(parts[2] if len(parts) > 2 else ""):
            if key in dev:
                dev[key] = val
        devices.append(dev)
    return devices


def parse_getprop(text):
    """Parse ``adb shell getprop`` lines like ``[ro.product.model]: [Pixel 7]``."""
    props = {}
    for line in text.splitlines():
        m = re.match(r"^\[(.+?)\]: \[(.*)\]\s*$", line.strip())
        if m:
            props[m.group(1)] = m.group(2)
    return props


def parse_battery(text):
    """Parse ``adb shell dumpsys battery`` into a dict with ints/bools where obvious."""
    out = {}
    for line in text.splitlines():
        if ":" not in line or line.startswith("Current Battery"):
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if val in ("true", "false"):
            out[key] = val == "true"
        elif re.fullmatch(r"-?\d+", val):
            out[key] = int(val)
        else:
            out[key] = val
    return out


def parse_idevice_id(text):
    """Parse ``idevice_id -l`` (one UDID per line)."""
    return [l.strip() for l in text.splitlines() if l.strip()]


def parse_ideviceinfo(data):
    """Parse ``ideviceinfo -x`` (XML plist) into a dict. Returns {} if invalid."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    try:
        value = plistlib.loads(data)
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}
