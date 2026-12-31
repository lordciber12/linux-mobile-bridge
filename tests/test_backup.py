import ast
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from _util import fixture
from linux_mobile_bridge import backup, cli, runner as runner_mod, safety
from linux_mobile_bridge.runner import FakeRunner, RunResult
from linux_mobile_bridge.safety import ActionClass

UDID = "00008030-001C195A3E88802E"
SERIAL = "1A2B3C4D5E6F"


def read(path):
    with open(path) as fh:
        return fh.read()


def write(path, text):
    with open(path, "w") as fh:
        fh.write(text)


class BackupRunner(FakeRunner):
    """FakeRunner that also creates the files a real pull / idevicebackup2 would write."""

    def __init__(self, pull_ok=True):
        FakeRunner.__init__(self, {
            ("adb", ("devices", "-l")): fixture("adb_devices.txt"),
            ("adb", ("version",)): "Android Debug Bridge version 1.0.41\nVersion 34.0.0\n",
            ("idevice_id", ("-l",)): UDID + "\n",
            ("idevicename", ("-u", UDID)): "Maria's iPhone\n",
        })
        self.pull_ok = pull_ok

    def run(self, binary, args=(), timeout=None):
        args = [str(a) for a in args]
        if binary == "adb" and "pull" in args:
            self.responses[(binary, tuple(args))] = RunResult(0, "", "")
            FakeRunner.run(self, binary, args, timeout)  # safety + allowlist + record
            remote, local = args[-2], args[-1]
            target = os.path.join(local, os.path.basename(remote))
            os.makedirs(target, exist_ok=True)
            with open(os.path.join(target, "photo.jpg"), "wb") as fh:
                fh.write(b"jpeg:" + remote.encode())
            return RunResult(0 if self.pull_ok else 1, "", "")
        return FakeRunner.run(self, binary, args, timeout)

    def run_interactive(self, binary, args=()):
        args = [str(a) for a in args]
        self.responses[(binary, tuple(args))] = RunResult(0, "", "")
        res = FakeRunner.run_interactive(self, binary, args)
        with open(os.path.join(args[-1], "Manifest.db"), "wb") as fh:
            fh.write(b"fake")
        return res


def run(argv, runner=None, typed=None):
    out, err, asked = [], [], []

    def fake_input(prompt):
        asked.append(prompt)
        if typed is None:
            raise EOFError()
        return typed

    code = cli.main(argv, runner=runner or BackupRunner(), out=out.append, err=err.append,
                    input_fn=fake_input)
    return code, "\n".join(out), "\n".join(err), asked


class BackupBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dest = os.path.join(self.tmp, "b1")

    def make(self, device="5E6F", typed="5E6F", dest=None, runner=None, extra=()):
        return run(["backup", "create", device, "--dest", dest or self.dest] + list(extra),
                   runner=runner, typed=typed)


class CreateTests(BackupBase):
    def test_refused_without_consent(self):
        r = BackupRunner()
        code, out, err, asked = self.make(typed=None, runner=r)  # no input available
        self.assertEqual(code, 2)
        self.assertIn("refused", err)
        self.assertFalse(os.path.exists(self.dest))
        self.assertFalse([c for c in r.calls if "pull" in c[1]])
        self.assertIn(self.dest, out)  # the plan is shown before asking

    def test_wrong_confirmation_refused(self):
        for typed in ("yes", "--yes", "6F", "", "pixel_7"):
            r = BackupRunner()
            code, _, err, _ = self.make(typed=typed, runner=r)
            self.assertEqual(code, 2, typed)
            self.assertFalse(os.path.exists(self.dest))
            self.assertFalse([c for c in r.calls if "pull" in c[1]])

    def test_flags_need_both_and_right_value(self):
        cases = [["--yes-i-own-this-device"], ["--device-confirm", "5E6F"],
                 ["--yes-i-own-this-device", "--device-confirm", "0000"]]
        for extra in cases:
            r = BackupRunner()
            code, _, err, asked = self.make(runner=r, extra=extra, typed="5E6F")
            self.assertEqual(code, 2, extra)
            self.assertFalse(os.path.exists(self.dest))
            self.assertFalse([c for c in r.calls if "pull" in c[1]])

    def test_android_create_writes_consent_and_manifest(self):
        r = BackupRunner()
        code, out, err, asked = self.make(runner=r, typed="Pixel_7")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(asked), 1)
        self.assertIn("adb backup", out)  # deprecation note
        pulls = [c for c in r.calls if "pull" in c[1]]
        self.assertEqual(len(pulls), 3)
        self.assertEqual(pulls[0][1][:3], ("-s", SERIAL, "pull"))
        with open(os.path.join(self.dest, "consent.json")) as fh:
            consent = json.load(fh)
        self.assertTrue(consent["device_id_masked"].endswith("5E6F"))
        self.assertNotIn(SERIAL, json.dumps(consent))
        self.assertEqual(consent["scope"]["folders"], ["/sdcard/DCIM", "/sdcard/Pictures", "/sdcard/Download"])
        self.assertEqual(consent["destination"], self.dest)
        self.assertIn("created_utc", consent)
        self.assertIn("adb", consent["tool_versions"])
        manifest = read(os.path.join(self.dest, "manifest.sha256"))
        self.assertIn("files/sdcard/DCIM/photo.jpg", manifest)
        self.assertIn("consent.json", manifest)
        self.assertEqual(run(["backup", "verify", self.dest])[0], 0)

    def test_flags_consent(self):
        code, _, err, asked = self.make(extra=["--yes-i-own-this-device", "--device-confirm", "5E6F"],
                                        typed=None, runner=BackupRunner())
        self.assertEqual(code, 0, err)
        self.assertEqual(asked, [])
        with open(os.path.join(self.dest, "consent.json")) as fh:
            self.assertEqual(json.load(fh)["consent"], "flags")

    def test_custom_folders_and_bad_folder(self):
        r = BackupRunner()
        code, _, err, _ = self.make(runner=r, extra=["--folders", "/sdcard/Music"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len([c for c in r.calls if "pull" in c[1]]), 1)
        for bad in ("sdcard/x", "/sdcard/../data", "/"):
            r = BackupRunner()
            code, _, err, _ = self.make(runner=r, extra=["--folders", bad], dest=self.dest + "x")
            self.assertEqual(code, 1, bad)
            self.assertIn("Invalid folder", err)
            self.assertFalse([c for c in r.calls if "pull" in c[1]])

    def test_failed_pull_reported(self):
        code, _, err, _ = self.make(runner=BackupRunner(pull_ok=False))
        self.assertEqual(code, 1)
        self.assertIn("Could not copy", err)

    def test_no_overwrite_existing_dir(self):
        os.mkdir(self.dest)
        marker = os.path.join(self.dest, "keep.txt")
        write(marker, "mine")
        r = BackupRunner()
        code, _, err, asked = self.make(runner=r)
        self.assertEqual(code, 1)
        self.assertIn("overwritten", err)
        self.assertEqual(read(marker), "mine")
        self.assertEqual(os.listdir(self.dest), ["keep.txt"])
        self.assertFalse([c for c in r.calls if "pull" in c[1]])
        self.assertEqual(asked, [])

    def test_default_dest_uses_home_and_masked_id(self):
        with mock.patch.dict(os.environ, {"HOME": self.tmp}):
            code, out, err, _ = run(["backup", "create", "5E6F"], typed="5E6F")
            self.assertEqual(code, 0, err)
            root = os.path.join(self.tmp, "LinuxMobileBridge", "backups")
            names = os.listdir(root)
            self.assertEqual(len(names), 1)
            self.assertTrue(names[0].startswith("xxxx") and "5E6F" in names[0])
            self.assertNotIn(SERIAL, names[0])
            code, out, _, _ = run(["backup", "list"])
            self.assertIn(names[0], out)
            self.assertEqual(code, 0)

    def test_ios_never_reads_a_password(self):
        r = BackupRunner()
        with mock.patch("getpass.getpass", side_effect=AssertionError("password read")), \
                mock.patch("sys.stdin") as stdin:
            code, out, err, asked = self.make(device="Maria's iPhone", runner=r, typed="Maria's iPhone")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(asked), 1)  # only the device confirmation
        self.assertNotIn("assword", asked[0])
        stdin.read.assert_not_called()
        stdin.readline.assert_not_called()
        self.assertEqual(r.calls[-1], ("idevicebackup2", ("-u", UDID, "backup",
                                                         os.path.join(self.dest, "ios-backup"))))
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "ios-backup", "Manifest.db")))
        self.assertEqual(run(["backup", "verify", self.dest])[0], 0)

    def test_ios_refused_without_consent(self):
        r = BackupRunner()
        code, *_ = self.make(device="Maria's iPhone", runner=r, typed="nope")
        self.assertEqual(code, 2)
        self.assertFalse([c for c in r.calls if c[0] == "idevicebackup2"])


class VerifyTests(BackupBase):
    def setUp(self):
        BackupBase.setUp(self)
        self.assertEqual(self.make()[0], 0)
        self.photo = os.path.join(self.dest, "files", "sdcard", "DCIM", "photo.jpg")

    def test_ok(self):
        code, out, _, _ = run(["backup", "verify", self.dest])
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_tampered(self):
        with open(self.photo, "ab") as fh:
            fh.write(b"x")
        code, out, _, _ = run(["backup", "verify", self.dest])
        self.assertEqual(code, 1)
        self.assertIn("1 changed", out)
        self.assertIn("files/sdcard/DCIM/photo.jpg", out)

    def test_missing(self):
        os.remove(self.photo)
        code, out, _, _ = run(["backup", "verify", self.dest, "--json"])
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["missing"], ["files/sdcard/DCIM/photo.jpg"])
        self.assertFalse(data["ok"])

    def test_extra(self):
        write(os.path.join(self.dest, "new.txt"), "x")
        code, out, _, _ = run(["--lang", "es", "backup", "verify", self.dest])
        self.assertEqual(code, 1)
        self.assertIn("1 sobran", out)
        self.assertIn("new.txt", out)

    def test_not_a_backup(self):
        code, _, err, _ = run(["backup", "verify", self.tmp])
        self.assertEqual(code, 1)
        self.assertIn("Not a backup", err)

    def test_list_dest(self):
        code, out, _, _ = run(["backup", "list", "--dest", self.tmp, "--json"])
        data = json.loads(out)
        self.assertEqual([b["name"] for b in data["backups"]], ["b1"])
        self.assertEqual(data["backups"][0]["platform"], "android")
        code, out, _, _ = run(["backup", "list", "--dest", os.path.join(self.tmp, "none")])
        self.assertIn("No backups", out)


class RestoreTests(unittest.TestCase):
    def test_restore_plan_executes_nothing(self):
        for argv in (["backup", "restore-plan"], ["--lang", "es", "backup", "restore-plan"]):
            r = BackupRunner()
            code, out, _, asked = run(argv, runner=r)
            self.assertEqual(code, 0)
            self.assertEqual(r.calls, [])
            self.assertEqual(asked, [])
            self.assertIn("overwrite" if "es" not in argv else "sobrescribe", out)

    def test_restore_is_forbidden_everywhere(self):
        for binary, args in [("idevicebackup2", ["restore", "/x"]), ("idevicebackup2", ["-u", "A1", "restore", "/x"]),
                             ("idevicebackup2", ["erase"]), ("idevicebackup2", ["encryption", "off"]),
                             ("adb", ["restore", "/x"]), ("adb", ["backup", "-all"])]:
            with self.subTest(args=args):
                self.assertEqual(runner_mod.classify(binary, args), ActionClass.FORBIDDEN)
                for rn in (FakeRunner(), runner_mod.Runner()):
                    with self.assertRaises(safety.SafetyError):
                        rn.run(binary, args)
                    with self.assertRaises(safety.SafetyError):
                        rn.run_interactive(binary, args)

    def test_allowlist_is_narrow(self):
        self.assertEqual(runner_mod.classify("idevicebackup2", ["backup", "/tmp/x"]), ActionClass.LOCAL_WRITE)
        self.assertEqual(runner_mod.classify("adb", ["pull", "/sdcard/x"]), ActionClass.LOCAL_WRITE)
        self.assertTrue(runner_mod.is_local_write_allowlisted("adb", ["-s", "AB12", "pull", "/sdcard/x", "/tmp/y"]))
        for binary, args in [("adb", ["pull", "-a", "/sdcard/x", "/tmp/y"]), ("adb", ["pull", "/sdcard/x"]),
                             ("adb", ["push", "/tmp/y", "/sdcard/x"]), ("adb", ["pull", "sdcard/x", "/tmp/y"]),
                             ("idevicebackup2", ["backup"]), ("idevicebackup2", ["backup", "--full", "/tmp/x"]),
                             ("idevicebackup2", ["--password", "x", "backup", "/tmp/x"])]:
            self.assertFalse(runner_mod.is_local_write_allowlisted(binary, args), args)
            with self.assertRaises(runner_mod.NotAllowlisted):
                FakeRunner().run(binary, args)
        with self.assertRaises(runner_mod.NotAllowlisted):  # adb pull is not interactive
            FakeRunner().run_interactive("adb", ["pull", "/sdcard/x", "/tmp/y"])


class StaticBackupTests(unittest.TestCase):
    def test_backup_module_has_no_restore_or_password_code(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "linux_mobile_bridge", "backup.py")
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotIn(node.value.lower(), ("restore", "erase", "getpass", "push", "--password"))
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] + [getattr(node, "module", None) or ""]
                self.assertFalse([n for n in names if "getpass" in n or "subprocess" in n])
            if isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, ("getpass", "stdin"))


if __name__ == "__main__":
    unittest.main()
