"""The AFU is discovered by its iBeacon too: its adverts usually come without the name."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from homeassistant.components.bluetooth.match import ble_device_matches

MANIFEST = Path(__file__).parents[1] / "custom_components/smart_scale/manifest.json"
# What every FG2508WB advertises while someone stands on it: no name, an Apple iBeacon with the model's UUID.
IBEACON = bytes.fromhex("0215c5b80ae6fb1645738608dfc5f4f0742200010001c4")


def advert(name, manufacturer_data):
    return SimpleNamespace(name=name, address="02:00:00:00:00:01", manufacturer_data=manufacturer_data,
                           service_data={}, service_uuids=[], connectable=True)


class AfuMatcherTest(unittest.TestCase):
    def setUp(self):
        self.matchers = json.loads(MANIFEST.read_text())["bluetooth"]

    def matches(self, info):
        return any(ble_device_matches({**m, "domain": "smart_scale"}, info) for m in self.matchers)

    def test_unnamed_ibeacon_advert(self):
        self.assertTrue(self.matches(advert("02:00:00:00:00:01", {76: IBEACON})))

    def test_named_advert(self):
        self.assertTrue(self.matches(advert("AFU-WL-TZ-A1", {})))

    def test_other_ibeacons_are_not_scales(self):
        other = bytes.fromhex("0215" + "11" * 16 + "00010001c4")
        self.assertFalse(self.matches(advert("phone", {76: other})))


if __name__ == "__main__":
    unittest.main()
