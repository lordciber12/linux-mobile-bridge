"""Safety policy: every command is classified before it can run."""

import enum
import os
import re


class ActionClass(enum.Enum):
    READ = "read"
    LOCAL_WRITE = "local_write"
    DEVICE_CHANGE = "device_change"
    FORBIDDEN = "forbidden"


REFUSAL = "refused by safety policy"


class SafetyError(Exception):
    """Raised when an action is refused."""


# Single tokens (lowercased, '-' and '_' removed) that are never allowed.
_FORBIDDEN_TOKENS = {
    "erase", "wipe", "wipedata", "factoryreset", "masterclear", "flash",
    "flashall", "flashing", "sideload", "idevicerestore", "root",
    "unroot", "su", "magisk", "remount", "disableverity", "jailbreak",
    "checkra1n", "palera1n", "frp", "bypass", "crack", "bruteforce",
    "unlockbootloader", "ideviceactivation", "activation", "icloud",
    "mdm", "spoof", "changepw",
    # Deleting anything on a device is never offered.
    "rm", "rmdir",
}

# Phrases matched against the normalised full command line.
_FORBIDDEN_PHRASES = [
    r"factory[\s_-]*reset", r"wipe[\s_-]*data", r"master[\s_-]*clear",
    r"oem\s+(un)?lock", r"flashing\s+(un)?lock", r"fastboot\s+oem",
    r"fastboot\s+(flash|erase|format|update)", r"adb\s+(.*\s)?sideload",
    r"google\s*account", r"find\s*(my|my\s*device)", r"anti[\s_-]*theft",
    r"remove[\s_-]*mdm", r"(imei|serial|udid|mac)[\s_-]*(spoof|change|set)",
    r"firmware", r"passcode.*(crack|brute|bypass)", r"backup.*password.*(crack|brute)",
]


def _normalise(token):
    return re.sub(r"[-_]", "", token.lower())


def forbidden_reason(binary, args):
    """Return a short reason if the command is forbidden, else None."""
    name = os.path.basename(binary).lower()
    toks = [str(a) for a in args]
    if _normalise(name) in _FORBIDDEN_TOKENS:
        return name
    if name == "idevicecrashreport":
        for t in toks:
            if t == "--keep" or (re.fullmatch(r"-[A-Za-z]+", t) and "k" in t[1:]):
                return "idevicecrashreport -k"
    if name == "afcclient":
        # Read-only Media (AFC) access: no writes/deletes and no app containers.
        for t in toks:
            if _normalise(t) in ("put", "rm", "mkdir", "ln", "mv", "rename", "truncate", "setfsize"):
                return "afcclient " + t
            if t in ("-a", "-c", "--documents", "--container", "--afc2") or t.startswith("--appid"):
                return "afcclient " + t
    if name == "irecovery":
        # Only "-q" (query) and "-n" (leave recovery mode) are ever used. Sending files,
        # commands, shells or exploits to the bootloader is refused.
        for t in toks:
            if t in ("-f", "-c", "-e", "-k", "-s", "-v") or t.startswith(("--file", "--exec", "--shell",
                                                                         "--exploit", "--payload")):
                return "irecovery " + t
    if name == "idevicebackup2":
        # Only "backup" is ever run. Anything that restores, erases or changes the
        # device or its backup settings is forbidden.
        for t in toks:
            if _normalise(t) in ("restore", "erase", "changepw", "encryption", "cloud"):
                return "idevicebackup2 " + t
    if name == "adb":
        sub = toks[2:3] if toks[:1] == ["-s"] else toks[:1]
        if sub and sub[0] in ("backup", "restore"):
            return "adb " + sub[0]
    if name == "fastboot":
        for t in toks:
            n = _normalise(t)
            if n.startswith("flash") or n in ("erase", "oem", "format", "update", "wipe"):
                return "fastboot " + t
    for t in toks:
        n = _normalise(t)
        if n in _FORBIDDEN_TOKENS:
            return t
    line = " ".join([name] + toks).lower()
    for pat in _FORBIDDEN_PHRASES:
        if re.search(pat, line):
            return pat
    return None


def is_forbidden(binary, args):
    return forbidden_reason(binary, args) is not None


def ensure_allowed(binary, args):
    reason = forbidden_reason(binary, args)
    if reason is not None:
        raise SafetyError("%s: %s %s" % (REFUSAL, os.path.basename(binary), " ".join(map(str, args))))


def confirmation_ok(typed, device_name, device_id):
    """A DEVICE_CHANGE needs the device name or the last 4 chars of its id.

    A bare ``--yes`` (or any empty/boolean value) is never enough.
    """
    if not isinstance(typed, str):
        return False
    typed = typed.strip()
    if not typed:
        return False
    if device_name and typed == device_name:
        return True
    if device_id and len(device_id) >= 4 and typed == device_id[-4:]:
        return True
    return False


def require_confirmation(action, typed, device_name, device_id):
    """Gate for DEVICE_CHANGE actions; raises SafetyError when not confirmed."""
    if action is ActionClass.FORBIDDEN:
        raise SafetyError(REFUSAL)
    if action is ActionClass.DEVICE_CHANGE and not confirmation_ok(typed, device_name, device_id):
        raise SafetyError("confirmation required: type the device name or the last 4 characters of its id")
    return True
