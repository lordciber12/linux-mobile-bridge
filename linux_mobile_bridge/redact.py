"""Redaction of identifiers from text and structured data."""

import re

PLACEHOLDER = "[REDACTED]"

_SENSITIVE_KEYS = (
    "serial", "udid", "uniquedeviceid", "imei", "meid", "iccid", "imsi", "mac",
    "wifiaddress", "bluetoothaddress", "ethernetaddress", "phone", "ssid",
    "ro.serialno", "ro.boot.serialno", "devicename", "uniquechipid",
)

_PATTERNS = [
    (re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{16}\b"), "[UDID]"),
    (re.compile(r"\b[0-9a-f]{40}\b"), "[UDID]"),
    (re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"), "[MAC]"),
    (re.compile(r"\b\d{15}\b"), "[IMEI]"),
    (re.compile(r"(?<![\w.])\+\d[\d \-()]{6,17}\d"), "[PHONE]"),
    (re.compile(r"(?i)\b(ssid)(\s*[:=]\s*)(\"[^\"]*\"|\S+)"), r"\1\2[SSID]"),
]


def mask_id(value):
    """Mask an identifier keeping only the last 4 characters."""
    if not value:
        return value
    value = str(value)
    if len(value) <= 4:
        return "*" * len(value)
    return "*" * min(len(value) - 4, 8) + value[-4:]


def redact_text(text, known=()):
    """Redact IDs/IMEI/MAC/phones/SSIDs from free text. ``known`` are literal strings to scrub."""
    for item in sorted((k for k in known if k and len(str(k)) >= 4), key=lambda s: -len(str(s))):
        text = text.replace(str(item), PLACEHOLDER)
    for pat, repl in _PATTERNS:
        text = pat.sub(repl, text)
    return text


def _sensitive(key):
    k = str(key).lower().replace("_", "").replace("-", "")
    return any(s.replace(".", "") in k for s in _SENSITIVE_KEYS)


def redact_data(value, known=()):
    """Recursively redact a dict/list structure by key name and by content."""
    if isinstance(value, dict):
        return {k: (PLACEHOLDER if _sensitive(k) and v not in (None, "") else redact_data(v, known))
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_data(v, known) for v in value]
    if isinstance(value, str):
        return redact_text(value, known)
    if isinstance(value, bytes):
        return PLACEHOLDER
    return value
