"""Tests ohne Home Assistant: python3 -m unittest discover -s tests"""

import gzip
import hashlib
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from firmware import (  # noqa: E402
    BOUNDARY, Release, has_inputs, image_error, input_key, is_own_button, multipart, needs_restart, parse_release, parse_state, repo_for, version_tuple,
)

REPO = "dr-apple/xtreme-house-dc-dimmer"
URL = f"https://github.com/{REPO}/releases/download/v0.2.24/xhdc-0.2.24.bin"


class FirmwareTest(unittest.TestCase):
    def test_repo_and_inputs(self):
        for key, name, inputs in (
            ("xh16io", "16-channel-io", True), ("xh16io-flur", "16-channel-io", True),
            ("relais16-16-channel-relai", "16-channel-relay", False), ("xhdc_60019466e2bf", "dc-dimmer", False),
            ("xh25_788139", "2.5", True), ("xh1l_788139", "1l", True), ("xhsm_a81b8a", "s-mini", True), ("xhs60_a1b2c3", "iplug-s60", False), ("xhir_a1b2c3", "ir-bridge", True),
        ):
            self.assertEqual(repo_for(key), f"dr-apple/xtreme-house-{name}")
            self.assertEqual(has_inputs(key), inputs)
        self.assertIsNone(repo_for("xh16iox"))
        self.assertIsNone(repo_for("xh25_788139_in"))
        self.assertIsNone(repo_for("xh1l_788139_in"))
        self.assertEqual(input_key("xh1l_1"), "xh1l_1_in")
        self.assertIsNone(repo_for("xhsm_1_in"))
        self.assertEqual(input_key("xhsm_1"), "xhsm_1_in")
        self.assertTrue(has_inputs("xh25_788139_in"))
        self.assertEqual([input_key(k) for k in ("xh25_1", "xh25_1_in", "xh16io", "xhir_1")], ["xh25_1_in", "xh25_1_in", "xh16io", "xhir_1"])
        self.assertTrue(is_own_button("xhs60_a1b2c3_in_ch01"))
        self.assertFalse(is_own_button("xhs60_a1b2c3_ch01"))
        self.assertFalse(is_own_button("xh25_788139_in_ch01"))
        self.assertIsNone(repo_for(""))

    def test_versions(self):
        self.assertEqual(version_tuple("v0.1.34"), (0, 1, 34))
        self.assertEqual(version_tuple("abc"), ())
        self.assertLess(version_tuple("0.1.9"), version_tuple("0.1.10"))

    def test_needs_restart(self):
        self.assertTrue(needs_restart("xh16io", "0.1.33"))
        self.assertFalse(needs_restart("xh16io", "0.1.34"))
        self.assertTrue(needs_restart("relais16-x", "0.1.35"))
        self.assertFalse(needs_restart("xhdc_1", "0.2.23"))
        self.assertTrue(needs_restart("xhdc_1", None))

    def test_state(self):
        good = '{"installed_version":"0.1.34","latest_version":"0.1.34","ip":"192.168.0.97"}'
        self.assertEqual(parse_state(good), {"installed_version": "0.1.34", "latest_version": "0.1.34", "ip": "192.168.0.97"})
        for ip in ("8.8.8.8", "evil.example", "127.0.0.1", "0.0.0.0", "192.168.0.1/x", ""):
            self.assertNotIn("ip", parse_state(good.replace("192.168.0.97", ip)))
        for bad in ("", "kaputt", "[]", "null"):
            self.assertEqual(parse_state(bad), {})

    def test_release(self):
        data = {"tag_name": "v0.2.24", "body": "Neu", "assets": [
            {"name": "liesmich.txt", "browser_download_url": URL + ".txt"},
            {"name": "xhdc-0.2.24.bin", "browser_download_url": URL, "digest": "sha256:ab"}]}
        release = parse_release(REPO, data)
        self.assertEqual((release.version, release.url, release.notes, release.sha256), ("0.2.24", URL, "Neu", "ab"))
        # Das Abbild für USB darf nie als Update ans Gerät gehen, egal in welcher Reihenfolge
        usb = {"name": "xhdc-0.2.24.factory.bin", "browser_download_url": URL.replace(".bin", ".factory.bin")}
        self.assertEqual(parse_release(REPO, {**data, "assets": [usb, *data["assets"]]}).url, URL)
        self.assertIsNone(parse_release(REPO, {**data, "assets": [usb]}))
        self.assertIsNone(parse_release(REPO, {**data, "assets": []}))
        self.assertIsNone(parse_release("dr-apple/anderes", data))
        self.assertIsNone(parse_release(REPO, {**data, "tag_name": "test"}))

    def test_packed_image(self):
        url = "https://github.com/dr-apple/xtreme-house-s-mini/releases/download/v0.1.0/xhsm-0.1.0.bin"
        raw = b"\xe9" + random.Random(1).randbytes(300_000)
        packed = gzip.compress(raw)
        self.assertIsNone(image_error(packed, Release("0.1.0", url, "", "", hashlib.sha256(packed).hexdigest())))
        self.assertIsNotNone(image_error(packed, Release("0.1.0", url, "", "", "00")))
        release = Release("0.1.0", url, "", "", None)
        for bad in (raw, packed[:-9], packed + b"x", gzip.compress(b"\x00" + raw), gzip.compress(raw * 4)):
            self.assertIsNotNone(image_error(bad, release))
        self.assertIsNotNone(image_error(packed, Release("0.1.0", URL, "", "", None)))  # andere Module nehmen nur ungepackte

    def test_image(self):
        image = b"\xe9" + bytes(200_000)
        release = Release("1.0.0", URL, "", "", hashlib.sha256(image).hexdigest())
        self.assertIsNone(image_error(image, release))
        self.assertIsNotNone(image_error(image[:-1], release))
        self.assertIsNotNone(image_error(b"\x00" + image[1:], release))
        self.assertIsNotNone(image_error(image[:50_000], release))
        self.assertIsNotNone(image_error(image * 10, release))

    def test_multipart(self):
        body = multipart(b"\xe9ABC")
        self.assertTrue(body.startswith(f"--{BOUNDARY}\r\n".encode()))
        self.assertIn(b"\r\n\r\n\xe9ABC\r\n--", body)
        self.assertTrue(body.endswith(f"--{BOUNDARY}--\r\n".encode()))


if __name__ == "__main__":
    unittest.main()
