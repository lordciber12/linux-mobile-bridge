import unittest

from _util import fixture
from linux_mobile_bridge import parsers


class ParserTests(unittest.TestCase):
    def test_adb_devices(self):
        devs = parsers.parse_adb_devices(fixture("adb_devices.txt"))
        self.assertEqual([d["id"] for d in devs], ["1A2B3C4D5E6F", "192.168.1.50:5555", "R58M12ABCDE"])
        self.assertEqual(devs[0]["state"], "device")
        self.assertEqual(devs[0]["model"], "Pixel_7")
        self.assertEqual(devs[1]["state"], "offline")
        self.assertEqual(devs[2]["state"], "unauthorized")
        self.assertIsNone(devs[2]["model"])

    def test_adb_devices_empty(self):
        self.assertEqual(parsers.parse_adb_devices("List of devices attached\n\n"), [])

    def test_getprop(self):
        props = parsers.parse_getprop(fixture("getprop.txt"))
        self.assertEqual(props["ro.product.model"], "Pixel 7")
        self.assertEqual(props["wifi.ssid.note"], "multi word value")
        self.assertEqual(props["ro.build.version.sdk"], "33")

    def test_battery(self):
        b = parsers.parse_battery(fixture("dumpsys_battery.txt"))
        self.assertEqual(b["level"], 87)
        self.assertIs(b["USB powered"], True)
        self.assertEqual(b["technology"], "Li-ion")

    def test_ideviceinfo(self):
        info = parsers.parse_ideviceinfo(fixture("ideviceinfo.xml"))
        self.assertEqual(info["ProductType"], "iPhone11,8")
        self.assertEqual(info["ProductVersion"], "16.6")

    def test_ideviceinfo_invalid(self):
        self.assertEqual(parsers.parse_ideviceinfo("not a plist"), {})

    def test_idevice_id(self):
        self.assertEqual(parsers.parse_idevice_id("abc\n\ndef\n"), ["abc", "def"])


if __name__ == "__main__":
    unittest.main()
