import unittest

from _util import fixture  # noqa: F401
from linux_mobile_bridge import runner, safety
from linux_mobile_bridge.safety import ActionClass

FORBIDDEN = [
    ("adb", ["shell", "recovery", "--wipe_data"]),
    ("adb", ["shell", "am", "broadcast", "-a", "android.intent.action.FACTORY_RESET"]),
    ("adb", ["sideload", "update.zip"]),
    ("adb", ["root"]),
    ("fastboot", ["flash", "boot", "boot.img"]),
    ("fastboot", ["erase", "userdata"]),
    ("fastboot", ["oem", "unlock"]),
    ("fastboot", ["flashing", "unlock"]),
    ("fastboot", ["format", "userdata"]),
    ("idevicerestore", ["-e", "firmware.ipsw"]),
    ("idevicecrashreport", ["-k", "/tmp/out"]),
    ("idevicecrashreport", ["-ek", "/tmp/out"]),
    ("checkra1n", []),
    ("adb", ["shell", "su", "-c", "id"]),
    ("tool", ["frp", "bypass"]),
    ("tool", ["crack", "passcode"]),
    ("adb", ["shell", "pm", "disable-user", "com.google.android.apps.adm", "anti-theft"]),
    ("tool", ["remove", "MDM"]),
]


class SafetyTests(unittest.TestCase):
    def test_forbidden_refused(self):
        for binary, args in FORBIDDEN:
            with self.subTest(binary=binary, args=args):
                self.assertEqual(runner.classify(binary, args), ActionClass.FORBIDDEN)
                with self.assertRaises(safety.SafetyError) as cm:
                    runner.FakeRunner().run(binary, args)
                self.assertIn("refused by safety policy", str(cm.exception))
                with self.assertRaises(safety.SafetyError):
                    runner.Runner().run(binary, args)

    def test_read_commands_allowed(self):
        reads = [
            ("adb", ["devices", "-l"]), ("adb", ["-s", "ABC123", "shell", "getprop"]),
            ("adb", ["shell", "getprop", "ro.product.model"]), ("adb", ["shell", "dumpsys", "battery"]),
            ("adb", ["kill-server"]), ("adb", ["start-server"]), ("adb", ["version"]),
            ("idevice_id", ["-l"]), ("ideviceinfo", ["-x"]), ("ideviceinfo", ["-u", "abc-123", "-x"]),
            ("idevicename", []), ("fastboot", ["devices"]),
        ]
        for binary, args in reads:
            with self.subTest(binary=binary, args=args):
                self.assertEqual(runner.classify(binary, args), ActionClass.READ)

    def test_non_allowlisted_not_read(self):
        self.assertEqual(runner.classify("adb", ["install", "app.apk"]), ActionClass.DEVICE_CHANGE)
        self.assertEqual(runner.classify("adb", ["pull", "/sdcard/x"]), ActionClass.LOCAL_WRITE)
        with self.assertRaises(runner.NotAllowlisted):
            runner.FakeRunner().run("adb", ["install", "app.apk"])
        with self.assertRaises(runner.NotAllowlisted):
            runner.FakeRunner().run("adb", ["shell", "getprop", "a; rm -rf /"])

    def test_confirmation(self):
        ok = safety.confirmation_ok
        self.assertTrue(ok("Pixel 7", "Pixel 7", "1A2B3C4D5E6F"))
        self.assertTrue(ok("5E6F", "Pixel 7", "1A2B3C4D5E6F"))
        for bad in (None, True, "", "  ", "yes", "--yes", "6F", "pixel 7", "5E6"):
            self.assertFalse(ok(bad, "Pixel 7", "1A2B3C4D5E6F"), bad)
        with self.assertRaises(safety.SafetyError):
            safety.require_confirmation(ActionClass.DEVICE_CHANGE, "--yes", "Pixel 7", "1A2B3C4D5E6F")
        self.assertTrue(safety.require_confirmation(ActionClass.DEVICE_CHANGE, "5E6F", "Pixel 7", "1A2B3C4D5E6F"))
        self.assertTrue(safety.require_confirmation(ActionClass.READ, None, "Pixel 7", "1A2B3C4D5E6F"))
        with self.assertRaises(safety.SafetyError):
            safety.require_confirmation(ActionClass.FORBIDDEN, "5E6F", "Pixel 7", "1A2B3C4D5E6F")


if __name__ == "__main__":
    unittest.main()
