import unittest

from afu_frames import MEASURED, SKIPPED
from custom_components.smart_scale.scales.afu_fg2508wb.protocol import StableWeight


def packet(grams, *, stable=True, kind=0xD5):
    data = bytearray(20)
    data[0] = 0xAC
    data[2:6] = (grams | (int(stable) << 31)).to_bytes(4, "big")
    data[18] = kind
    data[19] = sum(data[2:19]) & 31
    return data


class WeightTest(unittest.TestCase):
    def test_new_lock_after_unload(self):
        decode = StableWeight().feed
        self.assertEqual(decode(packet(5000)), 5)
        self.assertIsNone(decode(packet(5000)))
        self.assertIsNone(decode(packet(0, stable=False)))
        self.assertEqual(decode(packet(5000)), 5)

    def test_stored_or_damaged_notification(self):
        decode = StableWeight().feed
        self.assertIsNone(decode(packet(5000, kind=0xD8)))
        damaged = packet(5000)
        damaged[19] ^= 1
        self.assertIsNone(decode(damaged))


class ImpedanceAndProfileTest(unittest.TestCase):
    # Synthetic frames in the scale's layout (afu_frames.py).
    MEASURED, SKIPPED = MEASURED, SKIPPED

    def test_measured_impedance(self):
        from custom_components.smart_scale.scales.afu_fg2508wb.protocol import impedance
        self.assertEqual(impedance(self.MEASURED), (78.4, [520, 470]))
        self.assertIsNone(StableWeight().feed(self.MEASURED))

    def test_skipped_impedance_and_damage(self):
        from custom_components.smart_scale.scales.afu_fg2508wb.protocol import impedance
        self.assertEqual(impedance(self.SKIPPED), (78.7, []))
        damaged = bytearray(self.MEASURED)
        damaged[5] ^= 1
        self.assertIsNone(impedance(damaged))
        self.assertIsNone(impedance(packet(5000)))

    def test_weight_offset_codes(self):
        from custom_components.smart_scale.scales.afu_fg2508wb.protocol import impedance
        frame = bytearray(self.MEASURED)
        frame[4:6] = (1000 + 4 * 78.4 + 6 * 480).__round__().to_bytes(2, "big")
        frame[19] = (frame[19] & 0xE0) | (sum(frame[2:19]) & 31)
        self.assertAlmostEqual(impedance(bytes(frame))[1][0], 480, delta=0.2)

    def test_profile_layout(self):
        from custom_components.smart_scale.scales.afu_fg2508wb.protocol import profile_packet
        # AC 27, time, UTC offset in quarter hours, 00, user, height, 0000, age, sex, 0000, 03 00 D0, checksum
        for stamp, height, male, expected in (
            (0x6A000000, 172, True, "AC276A000000200001AC00002A0100000300D035"),
            (0x6A0000B4, 165, False, "AC276A0000B4200001A500002A0200000300D0E3"),
        ):
            got = profile_packet(timestamp=stamp, utc_offset_s=8 * 3600, height_cm=height, age=42, male=male)
            self.assertEqual(got.hex().upper(), expected)
            self.assertEqual(got[19], sum(got[2:19]) & 0xFF)
        with self.assertRaises(ValueError):
            profile_packet(timestamp=0, utc_offset_s=0, height_cm=20, age=42, male=True)


class LiveWeightTest(unittest.TestCase):
    def test_unstable_and_locked(self):
        from custom_components.smart_scale.scales.afu_fg2508wb.protocol import live_weight
        self.assertEqual(live_weight(packet(78500, stable=False)), (78.5, False))
        self.assertEqual(live_weight(packet(78400)), (78.4, True))
        self.assertIsNone(live_weight(packet(5000, kind=0xD8)))
