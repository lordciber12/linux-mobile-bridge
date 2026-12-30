import json
import unittest

from _util import fixture
from linux_mobile_bridge import cli
from linux_mobile_bridge.runner import FakeRunner

UDID = "00008030-001C195A3E88802E"


def fake():
    return FakeRunner({
        ("adb", ("devices", "-l")): fixture("adb_devices.txt"),
        ("adb", ("-s", "1A2B3C4D5E6F", "shell", "getprop")): fixture("getprop.txt"),
        ("adb", ("-s", "1A2B3C4D5E6F", "shell", "dumpsys", "battery")): fixture("dumpsys_battery.txt"),
        ("idevice_id", ("-l",)): UDID + "\n",
        ("idevicename", ("-u", UDID)): "Maria's iPhone\n",
        ("ideviceinfo", ("-u", UDID, "-x")): fixture("ideviceinfo.xml"),
    })


def run(argv, runner=None, which=None):
    out, err = [], []
    code = cli.main(argv, runner=runner or fake(), out=out.append, err=err.append, which=which)
    return code, "\n".join(out), "\n".join(err)


class CliTests(unittest.TestCase):
    def test_devices_masked(self):
        code, out, _ = run(["devices"])
        self.assertEqual(code, 0)
        self.assertNotIn("1A2B3C4D5E6F", out)
        self.assertNotIn(UDID, out)
        self.assertIn("5E6F", out)
        self.assertIn("ios", out)

    def test_devices_show_ids_json(self):
        code, out, _ = run(["devices", "--json", "--show-ids"])
        data = json.loads(out)
        self.assertEqual(len(data["devices"]), 4)
        self.assertEqual(data["devices"][0]["id"], "1A2B3C4D5E6F")

    def test_devices_demo(self):
        code, out, _ = run(["devices", "--demo"], runner=FakeRunner())
        self.assertEqual(code, 0)
        self.assertIn("FAKE", out)
        self.assertIn("DEMO", out)
        self.assertNotIn("FAKE-ANDROID-0001", out)
        code, out, _ = run(["--lang", "es", "devices", "--demo"], runner=FakeRunner())
        self.assertIn("FALSOS", out)

    def test_no_tools(self):
        code, out, err = run(["devices"], runner=FakeRunner())
        self.assertEqual(code, 1)
        self.assertIn("adb", err)

    def test_info_android(self):
        code, out, _ = run(["info", "5E6F"])
        self.assertEqual(code, 0, out)
        self.assertIn("Pixel 7", out)
        self.assertIn("level: 87", out)
        self.assertNotIn("1A2B3C4D5E6F", out)

    def test_info_ios_json(self):
        code, out, _ = run(["info", "Maria's iPhone", "--json"])
        data = json.loads(out)
        self.assertEqual(data["ProductVersion"], "16.6")
        self.assertNotIn("F2LXYZ123ABC", out)
        self.assertNotIn(UDID, out)

    def test_info_unknown(self):
        code, _, err = run(["info", "nothing"])
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_report_redacted_by_default(self):
        for dev in ("5E6F", "Maria's iPhone"):
            code, out, _ = run(["report", dev])
            self.assertEqual(code, 0)
            for secret in ("1A2B3C4D5E6F", "F2LXYZ123ABC", UDID, "a4:83", "+34", "Maria"):
                self.assertNotIn(secret, out)
            self.assertIn("redacted", out)

    def test_report_unredacted_flag(self):
        code, out, _ = run(["report", "5E6F", "--unredacted", "--json"])
        self.assertIn("1A2B3C4D5E6F", out)
        self.assertFalse(json.loads(out)["redacted"])

    def test_doctor(self):
        code, out, _ = run(["doctor"], which=lambda n: None)
        self.assertEqual(code, 0)
        self.assertIn("android-tools", out)
        self.assertIn("libimobiledevice-utils", out)
        code, out, _ = run(["doctor"], which=lambda n: "/usr/bin/" + n)
        self.assertIn("All tools", out)
        code, out, _ = run(["doctor", "--json", "--lang", "es"], which=lambda n: None)
        self.assertFalse(json.loads(out)["tools"]["adb"])

    def test_no_command(self):
        self.assertEqual(run([])[0], 2)


if __name__ == "__main__":
    unittest.main()
