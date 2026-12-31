"""The single subprocess wrapper. Nothing else in the package spawns processes."""

import os
import re
import selectors
import subprocess
import time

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
    # shell ls -la|-ld PATH. adb joins arguments for the device's shell, so the path is
    # restricted to characters that the shell treats literally.
    if rest[:2] == ("shell", "ls") and len(rest) == 4 and rest[2] in ("-la", "-ld"):
        return safe_device_path(rest[3])
    return False


_SAFE_DEVICE_PATH = re.compile(r"^/[A-Za-z0-9._/@+=,-]*$")


def safe_device_path(value):
    """Absolute Android path made only of characters a shell does not interpret, no '..'."""
    return (isinstance(value, str) and bool(_SAFE_DEVICE_PATH.match(value))
            and ".." not in value.split("/"))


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


def remote_path_ok(value):
    """Absolute device path with no '.' or '..' components (never passed to a shell)."""
    return _path_ok(value) and not {".", ".."} & set(value.split("/"))


def _afc_ls_ok(args):
    """``afcclient -u UDID ls PATH``: lists the Media (AFC) area only."""
    return (len(args) == 4 and args[0] == "-u" and bool(_SAFE_ARG.match(args[1]))
            and args[2] == "ls" and remote_path_ok(args[3]))


def _afc_get_ok(args):
    """``afcclient -u UDID get REMOTE LOCAL``: copies a Media file to this computer only."""
    return (len(args) == 5 and args[0] == "-u" and bool(_SAFE_ARG.match(args[1]))
            and args[2] == "get" and remote_path_ok(args[3]) and _path_ok(args[4]))


# Device-changing commands. They run ONLY through run_change(), which demands the typed
# confirmation. Every one of them is exact; nothing here can delete or erase anything.
def _adb_push_ok(args):
    rest = _strip_serial(list(args))
    return (len(rest) == 3 and rest[0] == "push" and _path_ok(rest[1])
            and safe_device_path(rest[2]) and rest[2] != "/")


def _adb_reboot_ok(args):
    rest = _strip_serial(list(args))
    return rest[:1] == ["reboot"] and (len(rest) == 1 or (len(rest) == 2 and rest[1] in ("recovery", "bootloader")))


def _crashreport_ok(args):
    """``idevicecrashreport -u UDID DIR``. No other option is ever passed (-k is FORBIDDEN)."""
    return len(args) == 3 and args[0] == "-u" and bool(_SAFE_ARG.match(args[1])) and _path_ok(args[2])


_CHANGE_CHECKS = {
    "adb": lambda a: _adb_push_ok(a) or _adb_reboot_ok(a),
    "irecovery": lambda a: list(a) == ["-n"],
    "idevicecrashreport": _crashreport_ok,
}


def _logcat_ok(args):
    rest = _strip_serial(list(args))
    return rest in (["logcat"], ["logcat", "-d"])


def _syslog_ok(args):
    args = list(args)
    return args == [] or (len(args) == 2 and args[0] == "-u" and bool(_SAFE_ARG.match(args[1])))


# Read-only streams that are stopped by a time and a line limit.
_STREAM_CHECKS = {"adb": _logcat_ok, "idevicesyslog": _syslog_ok}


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
    "afcclient": _afc_ls_ok,
    "irecovery": lambda a: list(a) == ["-q"],
}

# Commands that only write on this computer. They are not READ, but they are
# the only non-read commands the runner will execute.
_LOCAL_WRITE_CHECKS = {
    "adb": _adb_pull_ok,
    "idevicebackup2": _idevicebackup2_ok,
    "afcclient": _afc_get_ok,
}

# Known commands that only write on the computer, not on the device.
_LOCAL_WRITE = {("adb", "pull"), ("idevicebackup2", "backup")}


def is_allowlisted(binary, args):
    check = _CHECKS.get(os.path.basename(binary))
    return bool(check and check([str(a) for a in args]))


def is_local_write_allowlisted(binary, args):
    check = _LOCAL_WRITE_CHECKS.get(os.path.basename(binary))
    return bool(check and check([str(a) for a in args]))


def is_change_allowlisted(binary, args):
    check = _CHANGE_CHECKS.get(os.path.basename(binary))
    return bool(check and check([str(a) for a in args]))


def is_stream_allowlisted(binary, args):
    check = _STREAM_CHECKS.get(os.path.basename(binary))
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
    if (name, sub[0] if sub else None) in _LOCAL_WRITE or is_local_write_allowlisted(binary, args):
        return ActionClass.LOCAL_WRITE
    return ActionClass.DEVICE_CHANGE


def _is_pull(binary, args):
    """adb pull / afcclient get: they only write on this computer."""
    return os.path.basename(binary) in ("adb", "afcclient") and is_local_write_allowlisted(binary, args)


def _check_change(binary, args, typed, device_name, device_id):
    """Gate for DEVICE_CHANGE commands: not forbidden, exactly allowlisted, typed confirmation."""
    args = [str(a) for a in args]
    safety.ensure_allowed(binary, args)
    if not is_change_allowlisted(binary, args):
        raise NotAllowlisted("command not in device-change allowlist: %s %s" % (binary, " ".join(args)))
    safety.require_confirmation(ActionClass.DEVICE_CHANGE, typed, device_name, device_id)
    return args


def _check_stream(binary, args, seconds, max_lines):
    args = [str(a) for a in args]
    safety.ensure_allowed(binary, args)
    if not is_stream_allowlisted(binary, args):
        raise NotAllowlisted("command not in stream allowlist: %s %s" % (binary, " ".join(args)))
    if not (isinstance(seconds, int) and seconds > 0 and isinstance(max_lines, int) and max_lines > 0):
        raise RunnerError("a stream needs a time limit and a line limit")
    return args


MAX_LINE_BYTES = 1 << 20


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

    def run_change(self, binary, args, typed, device_name, device_id, timeout=None):
        """Run an allowlisted DEVICE_CHANGE command. Refuses unless ``typed`` is the device
        name or the last 4 characters of its id (a bare --yes is never enough)."""
        args = _check_change(binary, args, typed, device_name, device_id)
        try:
            proc = subprocess.run([binary] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=timeout or 600, check=False)
        except FileNotFoundError:
            raise ToolMissing(binary)
        except subprocess.TimeoutExpired:
            raise RunnerError("timeout running %s" % binary)
        return RunResult(proc.returncode, proc.stdout.decode("utf-8", "replace"),
                         proc.stderr.decode("utf-8", "replace"))

    def stream(self, binary, args, seconds, max_lines):
        """Read-only output stream, stopped after ``seconds`` or ``max_lines`` (the child is
        terminated). Returns ``(lines, reason, returncode)``; reason is finished|seconds|max_lines."""
        args = _check_stream(binary, args, seconds, max_lines)
        try:
            proc = subprocess.Popen([binary] + args, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            raise ToolMissing(binary)
        lines, buf, reason = [], b"", "finished"
        deadline = time.monotonic() + seconds
        fd = proc.stdout.fileno()
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(fd, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        reason = "seconds"
                        break
                    if not sel.select(min(remaining, 0.5)):
                        continue
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    buf += chunk
                    parts = buf.split(b"\n")
                    buf = parts.pop()
                    lines.extend(parts)
                    if len(lines) >= max_lines:
                        reason = "max_lines"
                        break
                    if len(buf) > MAX_LINE_BYTES:
                        buf = buf[:MAX_LINE_BYTES]
                        break
        finally:
            rc = proc.poll()
            if rc is None:
                proc.terminate()
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            proc.stdout.close()
        if reason == "finished" and buf:
            lines.append(buf)
        return ([ln.decode("utf-8", "replace").rstrip("\r") for ln in lines[:max_lines]], reason, rc)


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

    def run_change(self, binary, args, typed, device_name, device_id, timeout=None):
        """Same gate as Runner.run_change; records the call only when it would have run."""
        args = _check_change(binary, args, typed, device_name, device_id)
        self.calls.append((binary, tuple(args)))
        resp = self.responses.get((binary, tuple(args)))
        if resp is None:
            raise ToolMissing(binary)
        if isinstance(resp, Exception):
            raise resp
        return resp if isinstance(resp, RunResult) else RunResult(0, str(resp), "")

    def stream(self, binary, args, seconds, max_lines):
        """Response is a string of output lines (or RunResult-like with stdout)."""
        args = _check_stream(binary, args, seconds, max_lines)
        self.calls.append((binary, tuple(args)))
        resp = self.responses.get((binary, tuple(args)))
        if resp is None:
            raise ToolMissing(binary)
        if isinstance(resp, Exception):
            raise resp
        text = resp.stdout if isinstance(resp, RunResult) else resp
        lines = text.splitlines()
        if len(lines) > max_lines:
            return lines[:max_lines], "max_lines", None
        return lines, "finished", 0
