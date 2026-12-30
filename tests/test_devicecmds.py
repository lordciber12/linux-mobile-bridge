"""Tests for ``lmb files``, ``lmb logs`` and ``lmb recover`` (fake runner, temp dirs, fake binaries)."""
import ast
import json
import os
import shutil
import stat
import tempfile
import time
import unittest
from unittest import mock

from _util import fixture
from linux_mobile_bridge import cli, runner as runner_mod, safety
from linux_mobile_bridge.runner import FakeRunner, NotAllowlisted, RunResult, Runner
from linux_mobile_bridge.safety import ActionClass

SERIAL = "1A2B3C4D5E6F"
UDID = "00008030-001C195A3E88802E"
NAME = "Pixel_7"
PHONE = "Maria's iPhone"


def base_responses():
    return {
        ("adb", ("devices", "-l")): fixture("adb_devices.txt"),
        ("idevice_id", ("-l",)): UDID + "\n",
        ("idevicename", ("-u", UDID)): PHONE + "\n",
    }


def A(*a):
    return ("adb", ("-s", SERIAL) + a)


def ok(text=""):
    return RunResult(0, text, "")


def missing_file(path):
    return RunResult(1, "", "ls: %s: No such file or directory" % path)


def has_afc(name):
    return "/usr/bin/afcclient" if name == "afcclient" else None


def run(argv, responses=None, typed=None, which=None, lang="en"):
    resp = base_responses()
    resp.update(responses or {})
    fake = FakeRunner(resp)
    out, err, asked = [], [], []

    def ask(prompt):
        asked.append(prompt)
        out.append("<PROMPT>")
        if typed is None:
            raise EOFError
        return typed

    code = cli.main(["--lang", lang] + argv, runner=fake, out=out.append, err=err.append,
                    which=which or (lambda n: None), input_fn=ask)
    return code, "\n".join(out), "\n".join(err), fake, asked


def slurp(path):
    with open(path) as fh:
        return fh.read()


def calls_with(fake, word):
    return [c for c in fake.calls if word in c[1]]


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, *p):
        return os.path.join(self.tmp, *p)


# ------------------------------------------------------------------ files

class FilesPullTests(Tmp):
    def test_pull_refuses_existing_file_and_folder(self):
        for kind in ("file", "dir"):
            dest = self.path(kind)
            os.makedirs(dest)
            target = os.path.join(dest, "photo.jpg")
            if kind == "file":
                open(target, "w").close()
            else:
                os.mkdir(target)
            code, out, err, fake, _ = run(["files", "pull", "5E6F", "/sdcard/DCIM/photo.jpg", dest])
            self.assertEqual(code, 1, kind)
            self.assertIn("will not be overwritten", err)
            self.assertFalse(calls_with(fake, "pull"))

    def test_pull_copies_when_target_is_new(self):
        dest = self.path("new", "sub")
        code, out, err, fake, _ = run(
            ["files", "pull", "5E6F", "/sdcard/DCIM/photo.jpg", dest],
            {A("pull", "/sdcard/DCIM/photo.jpg", dest): ok()})
        self.assertEqual(code, 0, err)
        self.assertEqual(len(calls_with(fake, "pull")), 1)
        self.assertIn(os.path.join(dest, "photo.jpg"), out)

    def test_pull_rejects_dotdot(self):
        code, _, err, fake, _ = run(["files", "pull", "5E6F", "/sdcard/../data/x", self.tmp])
        self.assertEqual(code, 1)
        self.assertFalse(calls_with(fake, "pull"))

    def test_android_ls_and_bad_path(self):
        code, out, _, fake, _ = run(["files", "ls", "5E6F", "/sdcard"],
                                    {A("shell", "ls", "-la", "/sdcard"): ok("drwx DCIM\n")})
        self.assertEqual((code, out), (0, "drwx DCIM"))
        for bad in ("/sdcard; id", "/sdcard/$(id)", "/sd card", "/sdcard/../x", "sdcard"):
            code, _, err, fake, _ = run(["files", "ls", "5E6F", bad])
            self.assertEqual(code, 1, bad)
            self.assertFalse(calls_with(fake, "ls"), bad)


class FilesPushTests(Tmp):
    def setUp(self):
        Tmp.setUp(self)
        self.local = self.path("note.txt")
        with open(self.local, "w") as fh:
            fh.write("hello")

    def resp(self, remote_state="missing", remote="/sdcard/Download/note.txt"):
        r = {A("push", self.local, remote): ok("1 file pushed\n")}
        if remote_state == "missing":
            r[A("shell", "ls", "-ld", remote)] = missing_file(remote)
        elif remote_state == "file":
            r[A("shell", "ls", "-ld", remote)] = ok("-rw-rw---- 1 u0 u0 5 2026 " + remote)
        return r

    def push(self, typed, extra=(), responses=None, remote="/sdcard/Download/note.txt"):
        return run(["files", "push", "5E6F", self.local, remote] + list(extra),
                   responses or self.resp(remote=remote), typed=typed)

    def test_push_needs_confirmation(self):
        for typed in (None, "", "yes", "--yes", "6F", "pixel_7"):
            code, out, err, fake, _ = self.push(typed)
            self.assertEqual(code, 2, typed)
            self.assertFalse(calls_with(fake, "push"), typed)
            self.assertIn("ON THE DEVICE", out)       # effect shown before the prompt
            self.assertLess(out.index("ON THE DEVICE"), out.index("<PROMPT>"))

    def test_push_with_name_or_last4(self):
        for typed in (NAME, "5E6F"):
            code, out, err, fake, asked = self.push(typed)
            self.assertEqual(code, 0, err)
            self.assertEqual(len(calls_with(fake, "push")), 1)
            self.assertEqual(len(asked), 1)

    def test_push_flags(self):
        for extra in (["--yes-i-own-this-device"], ["--device-confirm", "5E6F"],
                      ["--yes-i-own-this-device", "--device-confirm", "0000"]):
            code, _, _, fake, _ = self.push(None, extra)
            self.assertEqual(code, 2, extra)
            self.assertFalse(calls_with(fake, "push"))
        code, _, err, fake, _ = self.push(None, ["--yes-i-own-this-device", "--device-confirm", "5E6F"])
        self.assertEqual(code, 0, err)

    def test_push_refuses_existing_remote_unless_overwrite(self):
        r = self.resp("file")
        code, out, err, fake, asked = self.push(NAME, responses=r)
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)
        self.assertFalse(asked)
        self.assertFalse(calls_with(fake, "push"))
        code, out, err, fake, asked = self.push(NAME, ["--overwrite"], responses=r)
        self.assertEqual(code, 0, err)
        self.assertIn("REPLACE", out)
        code, _, _, fake, _ = self.push(None, ["--overwrite"], responses=r)  # overwrite still needs typing
        self.assertEqual(code, 2)
        self.assertFalse(calls_with(fake, "push"))

    def test_push_into_existing_folder_checks_final_name(self):
        r = {A("shell", "ls", "-ld", "/sdcard/Download"): ok("drwxrwx--x 2 u0 u0 4096 /sdcard/Download"),
             A("shell", "ls", "-ld", "/sdcard/Download/note.txt"): ok("-rw 1 u0 u0 5 x"),
             A("push", self.local, "/sdcard/Download/note.txt"): ok()}
        code, _, err, fake, _ = self.push(NAME, remote="/sdcard/Download", responses=r)
        self.assertEqual(code, 2)
        self.assertFalse(calls_with(fake, "push"))
        code, _, err, fake, _ = self.push(NAME, ["--overwrite"], remote="/sdcard/Download", responses=r)
        self.assertEqual(code, 0, err)

    def test_push_unverifiable_or_unsafe_refused(self):
        r = {A("shell", "ls", "-ld", "/sdcard/Download/note.txt"): RunResult(1, "", "error: closed")}
        code, _, err, fake, _ = self.push(NAME, responses=r)
        self.assertEqual(code, 2)
        self.assertFalse(calls_with(fake, "push"))
        for bad in ("/sdcard/a;reboot", "/sdcard/a b", "/", "/sdcard/../x"):
            code, _, _, fake, _ = self.push(NAME, remote=bad)
            self.assertEqual(code, 1, bad)
            self.assertFalse(calls_with(fake, "push"), bad)

    def test_push_local_must_be_a_file(self):
        code, _, _, fake, _ = run(["files", "push", "5E6F", self.tmp, "/sdcard/x"], typed=NAME)
        self.assertEqual(code, 1)
        self.assertFalse(calls_with(fake, "push"))


class FilesIosTests(Tmp):
    def test_ios_list_and_get_use_afcclient_read_only(self):
        r = {("afcclient", ("-u", UDID, "ls", "/DCIM")): ok("100APPLE\n")}
        code, out, err, fake, _ = run(["files", "ls", "802E", "/DCIM"], r, which=has_afc)
        self.assertEqual(code, 0, err)
        self.assertIn("100APPLE", out)
        self.assertIn("never jailbreaks", out)
        dest = self.path("d")
        target = os.path.join(dest, "IMG_1.JPG")
        r = {("afcclient", ("-u", UDID, "get", "/DCIM/100APPLE/IMG_1.JPG", target)): ok()}
        code, out, err, fake, _ = run(["files", "pull", "802E", "/DCIM/100APPLE/IMG_1.JPG", dest], r, which=has_afc)
        self.assertEqual(code, 0, err)
        for binary, args in fake.calls:
            self.assertFalse({"put", "rm", "mkdir", "-f", "-a", "-c"} & set(args))
        open(target, "w").close()
        code, _, err, fake, _ = run(["files", "pull", "802E", "/DCIM/100APPLE/IMG_1.JPG", dest], r, which=has_afc)
        self.assertEqual(code, 1)
        self.assertIn("overwritten", err)
        self.assertFalse(calls_with(fake, "get"))

    def test_ios_without_afcclient_explains(self):
        code, out, err, fake, _ = run(["files", "ls", "802E", "/DCIM"])
        self.assertEqual(code, 1)
        self.assertIn("afcclient", err)
        self.assertIn("ifuse", err)
        self.assertFalse([c for c in fake.calls if c[0] == "afcclient"])
        code, _, err, _, _ = run(["files", "ls", "802E", "/DCIM"], lang="es")
        self.assertIn("ifuse", err)

    def test_ios_push_is_refused(self):
        local = self.path("a.txt")
        open(local, "w").close()
        code, _, err, fake, asked = run(["files", "push", "802E", local, "/Downloads/a.txt"], typed=PHONE,
                                        which=has_afc)
        self.assertEqual(code, 2)
        self.assertIn("read-only", err)
        self.assertFalse(asked)
        self.assertEqual([c for c in fake.calls if c[0] not in ("adb", "idevice_id", "idevicename")], [])

    def test_ios_write_commands_forbidden(self):
        for args in (["-u", UDID, "put", "/a", "/b"], ["-u", UDID, "rm", "/DCIM/x"], ["-u", UDID, "mkdir", "/x"],
                     ["-u", UDID, "-a", "com.app", "ls", "/"], ["-u", UDID, "-c", "com.app", "ls", "/"]):
            self.assertEqual(runner_mod.classify("afcclient", args), ActionClass.FORBIDDEN, args)
            with self.assertRaises(safety.SafetyError):
                FakeRunner().run("afcclient", args)
        self.assertEqual(runner_mod.classify("afcclient", ["-u", UDID, "ls", "/DCIM"]), ActionClass.READ)
        self.assertEqual(runner_mod.classify("afcclient", ["-u", UDID, "get", "/DCIM/a", "/tmp/a"]),
                         ActionClass.LOCAL_WRITE)


# ------------------------------------------------------------------ logs

class LogsTests(Tmp):
    def test_android_dump_saved_private_file(self):
        out_file = self.path("l.log")
        text = "\n".join("line %d serial %s" % (i, SERIAL) for i in range(5))
        code, out, err, fake, _ = run(["logs", "5E6F", "--out", out_file, "--redact"],
                                      {A("logcat", "-d"): text})
        self.assertEqual(code, 0, err)
        content = slurp(out_file)
        self.assertNotIn(SERIAL, content)
        self.assertIn("line 4", content)
        self.assertEqual(stat.S_IMODE(os.stat(out_file).st_mode), 0o600)
        self.assertIn("redacted", out)

    def test_unredacted_warns(self):
        code, out, _, _, _ = run(["logs", "5E6F", "--out", self.path("l.log")], {A("logcat", "-d"): "x"})
        self.assertEqual(code, 0)
        self.assertIn("private data", out)

    def test_max_lines_limit(self):
        out_file = self.path("l.log")
        run(["logs", "5E6F", "--out", out_file, "--max-lines", "3"],
            {A("logcat", "-d"): "\n".join(str(i) for i in range(50))})
        self.assertEqual(slurp(out_file).splitlines(), ["0", "1", "2"])

    def test_never_overwrites(self):
        out_file = self.path("l.log")
        with open(out_file, "w") as fh:
            fh.write("keep me")
        code, _, err, fake, _ = run(["logs", "5E6F", "--out", out_file], {A("logcat", "-d"): "new"})
        self.assertEqual(code, 1)
        self.assertIn("will not be overwritten", err)
        self.assertEqual(slurp(out_file), "keep me")
        self.assertFalse(calls_with(fake, "logcat"))

    def test_seconds_streams_without_dump_flag(self):
        code, _, err, fake, _ = run(["logs", "5E6F", "--out", self.path("l.log"), "--seconds", "2"],
                                    {A("logcat"): "a\nb"})
        self.assertEqual(code, 0, err)
        self.assertEqual(fake.calls[-1], ("adb", ("-s", SERIAL, "logcat")))

    def test_ios_uses_idevicesyslog(self):
        out_file = self.path("i.log")
        code, _, err, fake, _ = run(["logs", "802E", "--out", out_file, "--redact"],
                                    {("idevicesyslog", ("-u", UDID)): "boot " + UDID + "\nok"})
        self.assertEqual(code, 0, err)
        self.assertNotIn("001C195A3E88802E", slurp(out_file))

    def test_bad_limits_rejected_and_logcat_clear_not_allowed(self):
        for argv in (["logs", "5E6F", "--seconds", "0"], ["logs", "5E6F", "--max-lines", "-1"]):
            with self.assertRaises(SystemExit):
                run(argv)
        for args in (["logcat", "-c"], ["-s", SERIAL, "logcat", "-b", "all", "-c"], ["logcat", "-G", "1m"]):
            with self.assertRaises(NotAllowlisted):
                FakeRunner().stream("adb", args, 5, 5)
        with self.assertRaises(runner_mod.RunnerError):
            FakeRunner({("adb", ("logcat",)): "x"}).stream("adb", ["logcat"], 0, 5)


class RealStreamTests(Tmp):
    """The real Runner with fake shell-script binaries first on PATH."""

    def setUp(self):
        Tmp.setUp(self)
        self.bin = self.path("bin")
        os.mkdir(self.bin)
        patcher = mock.patch.dict(os.environ, {"PATH": self.bin + os.pathsep + os.environ.get("PATH", ""),
                                               "FAKE_ARGV": self.path("argv.txt")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def script(self, name, body):
        p = os.path.join(self.bin, name)
        with open(p, "w") as fh:
            fh.write("#!/bin/sh\n" + body)
        os.chmod(p, 0o755)

    def test_max_lines_stops_endless_stream(self):
        self.script("adb", 'i=0; while true; do echo "line $i"; i=$((i+1)); done\n')
        lines, reason, _ = Runner().stream("adb", ["logcat"], 30, 25)
        self.assertEqual((len(lines), reason), (25, "max_lines"))

    def test_seconds_stops_slow_stream(self):
        self.script("adb", 'while true; do echo tick; sleep 0.05; done\n')
        start = time.monotonic()
        lines, reason, _ = Runner().stream("adb", ["logcat"], 1, 100000)
        self.assertEqual(reason, "seconds")
        self.assertLess(time.monotonic() - start, 5)
        self.assertGreater(len(lines), 0)

    def test_finishes_by_itself(self):
        self.script("adb", 'echo one; echo two; printf three\n')
        lines, reason, rc = Runner().stream("adb", ["logcat", "-d"], 10, 100)
        self.assertEqual((lines, reason, rc), (["one", "two", "three"], "finished", 0))

    def test_crash_report_never_passes_keep_flag(self):
        self.script("idevicecrashreport", 'printf "%s\\n" "$@" > "$FAKE_ARGV"\n')
        self.script("idevice_id", 'echo ' + UDID + '\n')
        self.script("idevicename", 'echo "%s"\n' % PHONE)
        self.script("adb", 'true\n')
        dest = self.path("crash")
        out, err = [], []
        code = cli.main(["logs", "802E", "--crash-reports", dest], runner=Runner(), out=out.append,
                        err=err.append, input_fn=lambda p: "802E")
        self.assertEqual(code, 0, err)
        with open(self.path("argv.txt")) as fh:
            argv = fh.read().split("\n")[:-1]
        self.assertEqual(argv, ["-u", UDID, dest])


class CrashReportTests(Tmp):
    def test_confirmation_required_and_no_keep_flag(self):
        dest = self.path("crash")
        key = ("idevicecrashreport", ("-u", UDID, dest))
        code, out, err, fake, _ = run(["logs", "802E", "--crash-reports", dest], {key: ok()}, typed="nope")
        self.assertEqual(code, 2)
        self.assertFalse([c for c in fake.calls if c[0] == "idevicecrashreport"])
        self.assertFalse(os.path.exists(dest))
        self.assertLess(out.index("REMOVES"), out.index("<PROMPT>"))
        code, out, err, fake, _ = run(["logs", "802E", "--crash-reports", dest], {key: ok()}, typed=PHONE)
        self.assertEqual(code, 0, err)
        self.assertEqual([c for c in fake.calls if c[0] == "idevicecrashreport"], [key])
        self.assertTrue(os.path.isdir(dest))

    def test_existing_dest_refused_and_android_unsupported(self):
        code, _, err, fake, _ = run(["logs", "802E", "--crash-reports", self.tmp], typed=PHONE)
        self.assertEqual(code, 1)
        code, _, err, fake, _ = run(["logs", "5E6F", "--crash-reports", self.path("c")], typed=NAME)
        self.assertEqual(code, 1)

    def test_keep_option_is_forbidden_everywhere(self):
        for args in (["-k", "/tmp/x"], ["--keep", "/tmp/x"], ["-u", UDID, "-k", "/tmp/x"],
                     ["-ek", "/tmp/x"], ["-u", UDID, "-ke", "/tmp/x"]):
            self.assertEqual(runner_mod.classify("idevicecrashreport", args), ActionClass.FORBIDDEN, args)
            for r in (Runner(), FakeRunner()):
                with self.assertRaises(safety.SafetyError):
                    r.run_change("idevicecrashreport", args, "802E", PHONE, UDID)
        self.assertEqual(runner_mod.classify("idevicecrashreport", ["-u", UDID, "/tmp/x"]),
                         ActionClass.DEVICE_CHANGE)


# ------------------------------------------------------------------ recover

IRECOVERY = "CPID: 0x8015\nECID: 0x001c195a3e88802e\nMODE: %s\nPRODUCT: iPhone10,3\nNAME: d22ap\n"


class RecoverTests(unittest.TestCase):
    def go(self, adb="", fastboot="", irecovery=None, argv=("recover",), lang="en"):
        resp = {("adb", ("devices", "-l")): adb, ("fastboot", ("devices",)): fastboot,
                ("adb", ("kill-server",)): ok(), ("adb", ("start-server",)): ok()}
        if irecovery is not None:
            resp[("irecovery", ("-q",))] = irecovery
        return run(list(argv), resp, lang=lang)

    def test_states(self):
        cases = [
            ({"adb": "A1 unauthorized usb:1"}, "Allow USB debugging"),
            ({"adb": "A1 offline usb:1"}, "adb sees the phone but cannot talk"),
            ({"adb": "A1 recovery usb:1"}, "Reboot system now"),
            ({"fastboot": "F1\tfastboot"}, "never flashes"),
            ({"irecovery": IRECOVERY % "Recovery"}, "exit-recovery"),
            ({"irecovery": IRECOVERY % "DFU"}, "force-restart"),
            ({}, "No device was detected"),
        ]
        for kw, expect in cases:
            code, out, err, fake, _ = self.go(**kw)
            self.assertEqual(code, 0, kw)
            self.assertIn(expect, out, kw)
            self.assertIn("android-udev", out)       # general checklist, no invented vendor ids
            self.assertIn("usbmuxd", out)
            self.assertNotRegex(out, r"(?i)vendor\s*id\s*[:=]?\s*0x")
            self.assertEqual([c for c in fake.calls if c[1] in (("kill-server",), ("start-server",))], [])

    def test_good_device_and_spanish(self):
        code, out, _, _, _ = self.go(adb="A1 device usb:1")
        self.assertIn("looks fine", out)
        code, out, _, _, _ = self.go(adb="A1 unauthorized usb:1", lang="es")
        self.assertIn("depuración USB", out)

    def test_json(self):
        code, out, _, _, _ = self.go(adb="1A2B3C4D5E6F unauthorized usb:1", argv=("recover", "--json"))
        self.assertEqual(json.loads(out)["devices"][0]["state"], "unauthorized")
        self.assertNotIn(SERIAL, out)

    def test_restart_adb_order(self):
        code, out, err, fake, _ = self.go(argv=("recover", "--restart-adb"))
        self.assertEqual(code, 0, err)
        names = [c[1] for c in fake.calls if c[1] in (("kill-server",), ("start-server",))]
        self.assertEqual(names, [("kill-server",), ("start-server",)])

    def test_irecovery_query_is_read(self):
        self.assertEqual(runner_mod.classify("irecovery", ["-q"]), ActionClass.READ)


class RebootTests(unittest.TestCase):
    def reboot(self, typed, extra=(), dev="5E6F"):
        resp = {A("reboot"): ok(), A("reboot", "recovery"): ok(), A("reboot", "bootloader"): ok()}
        return run(["recover", "reboot", dev] + list(extra), resp, typed=typed)

    def test_needs_exact_confirmation_after_effect(self):
        for typed in (None, "", "yes", "--yes", "6F", "pixel_7", "true"):
            code, out, err, fake, _ = self.reboot(typed)
            self.assertEqual(code, 2, typed)
            self.assertFalse(calls_with(fake, "reboot"), typed)
            self.assertLess(out.index("RESTART"), out.index("<PROMPT>"))
        for typed in (NAME, "5E6F"):
            code, out, err, fake, _ = self.reboot(typed)
            self.assertEqual(code, 0, err)
            self.assertEqual(calls_with(fake, "reboot"), [A("reboot")])

    def test_targets(self):
        for target in ("recovery", "bootloader"):
            code, out, err, fake, _ = self.reboot(NAME, ["--to", target])
            self.assertEqual(code, 0, err)
            self.assertEqual(calls_with(fake, "reboot"), [A("reboot", target)])
            code, _, _, fake, _ = self.reboot("bad", ["--to", target])
            self.assertEqual(code, 2)
            self.assertFalse(calls_with(fake, "reboot"))
        for bad in ("sideload", "fastboot", "edl", "download"):
            with self.assertRaises(SystemExit):
                self.reboot(NAME, ["--to", bad])

    def test_flags_and_ios_and_state(self):
        code, _, _, fake, _ = self.reboot(None, ["--yes-i-own-this-device"])
        self.assertEqual(code, 2)
        code, _, err, fake, _ = self.reboot(None, ["--yes-i-own-this-device", "--device-confirm", "5E6F"])
        self.assertEqual(code, 0, err)
        code, _, err, fake, _ = self.reboot(PHONE, dev="802E")
        self.assertEqual(code, 2)
        self.assertFalse(calls_with(fake, "reboot"))
        code, _, err, fake, _ = self.reboot("ABCDE", dev="ABCDE")   # unauthorized device
        self.assertEqual(code, 1)
        self.assertFalse(calls_with(fake, "reboot"))


class ExitRecoveryTests(unittest.TestCase):
    def go(self, typed, mode="Recovery"):
        resp = {("irecovery", ("-q",)): IRECOVERY % mode, ("irecovery", ("-n",)): ok()}
        return run(["recover", "exit-recovery"], resp, typed=typed)

    def test_needs_exact_confirmation(self):
        for typed in (None, "", "yes", "--yes", "802", "iphone10,3"):
            code, out, err, fake, _ = self.go(typed)
            self.assertEqual(code, 2, typed)
            self.assertFalse(calls_with(fake, "-n"))
            self.assertLess(out.index("irecovery -n"), out.index("<PROMPT>"))
        for typed in ("iPhone10,3", "802e"):
            code, out, err, fake, _ = self.go(typed)
            self.assertEqual(code, 0, err)
            self.assertEqual(calls_with(fake, "-n"), [("irecovery", ("-n",))])

    def test_dfu_and_none_and_normal(self):
        code, _, err, fake, _ = self.go("iPhone10,3", mode="DFU")
        self.assertEqual(code, 1)
        self.assertIn("DFU", err)
        self.assertFalse(calls_with(fake, "-n"))
        code, _, err, fake, _ = run(["recover", "exit-recovery"], {}, typed="x")
        self.assertEqual(code, 1)
        code, _, err, fake, _ = self.go("iPhone10,3", mode="Normal")
        self.assertEqual(code, 1)
        self.assertFalse(calls_with(fake, "-n"))


class ForbiddenTests(unittest.TestCase):
    FORBIDDEN = [
        ("adb", ["sideload", "update.zip"]), ("adb", ["reboot", "sideload"]),
        ("adb", ["-s", SERIAL, "shell", "rm", "-rf", "/sdcard/DCIM"]), ("adb", ["shell", "rmdir", "/sdcard/x"]),
        ("adb", ["root"]), ("adb", ["shell", "su", "-c", "id"]),
        ("adb", ["shell", "recovery", "--wipe_data"]), ("adb", ["shell", "wipe", "data"]),
        ("fastboot", ["flash", "boot", "boot.img"]), ("fastboot", ["erase", "userdata"]),
        ("fastboot", ["oem", "unlock"]), ("fastboot", ["flashing", "unlock"]),
        ("fastboot", ["format", "userdata"]),
        ("idevicerestore", ["-e", "x.ipsw"]), ("idevicebackup2", ["restore", "/tmp/b"]),
        ("irecovery", ["-f", "ibss.img"]), ("irecovery", ["-s"]), ("irecovery", ["-c", "reboot"]),
        ("irecovery", ["-e", "payload"]),
        ("palera1n", []), ("checkra1n", []), ("tool", ["jailbreak"]), ("tool", ["frp", "bypass"]),
        ("tool", ["icloud", "bypass"]), ("tool", ["remove", "MDM"]), ("tool", ["crack", "passcode"]),
        ("tool", ["spoof", "imei"]), ("tool", ["factory-reset"]),
    ]

    def test_refused_by_every_entry_point(self):
        for binary, args in self.FORBIDDEN:
            with self.subTest(binary=binary, args=args):
                self.assertEqual(runner_mod.classify(binary, args), ActionClass.FORBIDDEN)
                for r in (Runner(), FakeRunner()):
                    with self.assertRaises(safety.SafetyError):
                        r.run(binary, args)
                    with self.assertRaises(safety.SafetyError):
                        r.run_change(binary, args, "5E6F", NAME, SERIAL)
                    with self.assertRaises(safety.SafetyError):
                        r.stream(binary, args, 5, 5)

    def test_run_change_only_runs_exact_allowlist(self):
        bad = [("adb", ["install", "a.apk"]), ("adb", ["shell", "reboot"]), ("adb", ["reboot", "edl"]),
               ("adb", ["reboot", "recovery", "now"]), ("adb", ["push", "/a", "/sdcard/a;id"]),
               ("adb", ["push", "rel", "/sdcard/a"]), ("adb", ["pull", "/sdcard/a", "/tmp"]),
               ("irecovery", ["-n", "-x"]), ("irecovery", ["-r"]), ("idevicediagnostics", ["restart"]),
               ("idevicecrashreport", ["/tmp/x"]), ("idevicecrashreport", ["-e", "-u", UDID, "/tmp/x"])]
        for binary, args in bad:
            with self.subTest(binary=binary, args=args):
                for r in (Runner(), FakeRunner()):
                    with self.assertRaises(NotAllowlisted):
                        r.run_change(binary, args, "5E6F", NAME, SERIAL)

    def test_run_change_itself_demands_confirmation(self):
        for typed in (None, "", "--yes", True, "6F"):
            for r in (Runner(), FakeRunner({("irecovery", ("-n",)): ok()})):
                with self.assertRaises(safety.SafetyError):
                    r.run_change("irecovery", ["-n"], typed, NAME, SERIAL)

    def test_device_change_is_not_runnable_as_read(self):
        for binary, args in (("adb", ["reboot"]), ("adb", ["push", "/tmp/a", "/sdcard/a"]),
                             ("irecovery", ["-n"]), ("idevicecrashreport", ["-u", UDID, "/tmp/c"])):
            self.assertEqual(runner_mod.classify(binary, args), ActionClass.DEVICE_CHANGE)
            for r in (Runner(), FakeRunner()):
                with self.assertRaises(NotAllowlisted):
                    r.run(binary, args)

    def test_no_forbidden_verbs_as_code_literals(self):
        pkg = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "linux_mobile_bridge")
        verbs = {"erase", "wipe", "flash", "sideload", "rm", "rmdir", "root", "su", "idevicerestore",
                 "jailbreak", "-k", "--keep", "oem", "unlock", "format", "restore"}
        for name in ("files.py", "logs.py", "recover.py", "runner.py"):
            with open(os.path.join(pkg, name), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn(node.value.lower(), verbs, name)


if __name__ == "__main__":
    unittest.main()
