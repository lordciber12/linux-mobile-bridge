"""The single subprocess wrapper. Nothing else in the package spawns processes."""

import os
import re
import subprocess

from . import safety
from .safety import ActionClass


class RunnerError(Exception):
    pass


class ToolMissing(RunnerError):
    pass


class NotAllowlisted(RunnerError):
    pass


class RunResult(object):
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    @property
    def ok(self):
        return self.returncode == 0


_SAFE_ARG = re.compile(r"^[A-Za-z0-9._:\-]+$")

# Exact read-only (binary, leading args) prefixes. A trailing "?" in a spec
# is handled by the helper functions below.
_ADB_FIXED = [
    ("devices", "-l"),
    ("shell", "dumpsys", "battery"),
    ("kill-server",),
    ("start-server",),
    ("version",),
]


def _strip_serial(args):
    """adb allows ``-s SERIAL`` before the subcommand."""
    if len(args) >= 2 and args[0] == "-s" and _SAFE_ARG.match(args[1]):
        return args[2:]
    return args


def _adb_ok(args):
    rest = tuple(_strip_serial(list(args)))
    if rest in _ADB_FIXED:
        return True
    # shell getprop [single property name]
    if rest[:2] == ("shell", "getprop") and len(rest) <= 3:
        return len(rest) == 2 or bool(_SAFE_ARG.match(rest[2]))
    return False


def _ideviceinfo_ok(args):
    args = list(args)
    i = 0
    seen = False
    while i < len(args):
        if args[i] == "-x":
            i += 1
        elif args[i] == "-u" and i + 1 < len(args) and _SAFE_ARG.match(args[i + 1]):
            i += 2
        else:
            return False
        seen = True
    return seen


def _idevicename_ok(args):
    args = list(args)
    return args == [] or (len(args) == 2 and args[0] == "-u" and bool(_SAFE_ARG.match(args[1])))


def _path_ok(value):
    """Absolute path, not an option, no control characters."""
    return (isinstance(value, str) and value.startswith("/") and len(value) > 1
            and not any(ord(c) < 32 for c in value))


def _adb_pull_ok(args):
    """``adb [-s SERIAL] pull REMOTE LOCAL``: copies device files to this computer only."""
    rest = _strip_serial(list(args))
    return len(rest) == 3 and rest[0] == "pull" and _path_ok(rest[1]) and _path_ok(rest[2])


def _idevicebackup2_ok(args):
    """``idevicebackup2 [-u UDID] backup DIR``. restore/erase/etc. are FORBIDDEN in safety.py."""
    args = list(args)
    if len(args) == 4 and args[0] == "-u" and _SAFE_ARG.match(args[1]):
        args = args[2:]
    return len(args) == 2 and args[0] == "backup" and _path_ok(args[1])


_CHECKS = {
    "adb": _adb_ok,
    "idevice_id": lambda a: list(a) == ["-l"],
    "ideviceinfo": _ideviceinfo_ok,
    "idevicename": _idevicename_ok,
    "fastboot": lambda a: list(a) == ["devices"],
}

# Commands that only write on this computer. They are not READ, but they are
# the only non-read commands the runner will execute.
_LOCAL_WRITE_CHECKS = {
    "adb": _adb_pull_ok,
    "idevicebackup2": _idevicebackup2_ok,
}

# Known commands that only write on the computer, not on the device.
_LOCAL_WRITE = {("adb", "pull"), ("idevicebackup2", "backup"), ("idevicecrashreport", None)}


def is_allowlisted(binary, args):
    check = _CHECKS.get(os.path.basename(binary))
    return bool(check and check([str(a) for a in args]))


def is_local_write_allowlisted(binary, args):
    check = _LOCAL_WRITE_CHECKS.get(os.path.basename(binary))
    return bool(check and check([str(a) for a in args]))


def classify(binary, args):
    """Classify a command into an ActionClass (unknown commands are DEVICE_CHANGE)."""
    args = [str(a) for a in args]
    if safety.is_forbidden(binary, args):
        return ActionClass.FORBIDDEN
    if is_allowlisted(binary, args):
        return ActionClass.READ
    name = os.path.basename(binary)
    sub = _strip_serial(args)[:1]
    if (name, sub[0] if sub else None) in _LOCAL_WRITE or (name, None) in _LOCAL_WRITE:
        return ActionClass.LOCAL_WRITE
    return ActionClass.DEVICE_CHANGE


def _is_pull(binary, args):
    return os.path.basename(binary) == "adb" and is_local_write_allowlisted(binary, args)


def _check_interactive(binary, args):
    args = [str(a) for a in args]
    safety.ensure_allowed(binary, args)
    if not (os.path.basename(binary) == "idevicebackup2" and is_local_write_allowlisted(binary, args)):
        raise NotAllowlisted("command not allowed interactively: %s %s" % (binary, " ".join(args)))
    return args


class Runner(object):
    """Runs allowlisted read-only commands with list args, a timeout and no shell."""

    def __init__(self, timeout=15):
        self.timeout = timeout

    def run(self, binary, args=(), timeout=None):
        args = [str(a) for a in args]
        safety.ensure_allowed(binary, args)
        if not (is_allowlisted(binary, args) or _is_pull(binary, args)):
            raise NotAllowlisted("command not in read-only allowlist: %s %s" % (binary, " ".join(args)))
        try:
            proc = subprocess.run(
                [binary] + args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout or self.timeout,
                check=False,
            )
        except FileNotFoundError:
            raise ToolMissing(binary)
        except subprocess.TimeoutExpired:
            raise RunnerError("timeout running %s" % binary)
        return RunResult(
            proc.returncode,
            proc.stdout.decode("utf-8", "replace"),
            proc.stderr.decode("utf-8", "replace"),
        )

    def run_interactive(self, binary, args=()):
        """Run an allowlisted local-write tool with the terminal's stdin/stdout/stderr
        inherited, so the tool's own prompts (e.g. its backup password) reach the user
        directly. This program never reads, stores or logs that input. No timeout."""
        args = _check_interactive(binary, args)
        try:
            proc = subprocess.run([binary] + args, check=False)
        except FileNotFoundError:
            raise ToolMissing(binary)
        return RunResult(proc.returncode, "", "")


class FakeRunner(object):
    """Test double. ``responses`` maps (binary, tuple(args)) to a RunResult/str/Exception.

    The same safety and allowlist checks as the real Runner are applied.
    Unknown commands behave like a missing tool. Bytes output is decoded.
    """

    def __init__(self, responses=None):
        self.responses = dict(responses or {})
        self.calls = []

    def run(self, binary, args=(), timeout=None):
        args = [str(a) for a in args]
        safety.ensure_allowed(binary, args)
        if not (is_allowlisted(binary, args) or _is_pull(binary, args)):
            raise NotAllowlisted("command not in read-only allowlist: %s %s" % (binary, " ".join(args)))
        self.calls.append((binary, tuple(args)))
        resp = self.responses.get((binary, tuple(args)))
        if resp is None:
            raise ToolMissing(binary)
        if isinstance(resp, Exception):
            raise resp
        if isinstance(resp, bytes):
            resp = resp.decode("utf-8")
        if isinstance(resp, str):
            resp = RunResult(0, resp, "")
        return resp

    def run_interactive(self, binary, args=()):
        """Same checks as Runner.run_interactive; records the call, reads no input."""
        args = _check_interactive(binary, args)
        self.calls.append((binary, tuple(args)))
        resp = self.responses.get((binary, tuple(args)))
        if resp is None:
            raise ToolMissing(binary)
        if isinstance(resp, Exception):
            raise resp
        return resp if isinstance(resp, RunResult) else RunResult(0, "", "")
