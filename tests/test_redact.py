import unittest

from _util import fixture
from linux_mobile_bridge import parsers, redact


class RedactTests(unittest.TestCase):
    def test_text_patterns(self):
        text = ("udid 00008030-001C195A3E88802E mac a4:83:e7:12:34:56 imei 356938035643809 "
                "phone +34 600 123 456 SSID: HomeNet")
        out = redact.redact_text(text)
        for secret in ("00008030", "a4:83", "356938035643809", "600 123", "HomeNet"):
            self.assertNotIn(secret, out)

    def test_known_values(self):
        self.assertNotIn("1A2B3C4D5E6F", redact.redact_text("serial=1A2B3C4D5E6F", ["1A2B3C4D5E6F"]))

    def test_data_ios(self):
        info = parsers.parse_ideviceinfo(fixture("ideviceinfo.xml"))
        out = str(redact.redact_data(info))
        for secret in ("F2LXYZ123ABC", "00008030", "a4:83", "+34", "Maria"):
            self.assertNotIn(secret, out)
        self.assertIn("iPhone11,8", out)

    def test_data_android(self):
        out = str(redact.redact_data(parsers.parse_getprop(fixture("getprop.txt"))))
        self.assertNotIn("1A2B3C4D5E6F", out)
        self.assertIn("Pixel 7", out)

    def test_mask_id(self):
        self.assertEqual(redact.mask_id("1A2B3C4D5E6F"), "********5E6F")
        self.assertEqual(redact.mask_id("abc"), "***")


if __name__ == "__main__":
    unittest.main()
