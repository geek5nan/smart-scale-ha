"""The V432 model against reference outputs of the vendor library, and how the integration uses it."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from custom_components.smart_scale.scales.xiaomi_ms3001 import composition
from custom_components.smart_scale.scales.xiaomi_ms3001.v432 import calculate

REFERENCE = json.loads((Path(__file__).parent / "fixtures" / "v432_reference.json").read_text())


class ReferenceTest(unittest.TestCase):
    def test_accepted_and_rejected_samples_match_the_vendor_library(self):
        for index, case in enumerate(REFERENCE):
            with self.subTest(sample=index):
                if case["outputs"] is None:
                    with self.assertRaises(ValueError):
                        calculate(**case["inputs"])
                    continue
                result = calculate(**case["inputs"])
                self.assertEqual(result, case["outputs"])
                for key, expected in case["outputs"].items():
                    self.assertIs(type(result[key]), type(expected), key)

    def test_invalid_contact_or_profile(self):
        inputs = REFERENCE[0]["inputs"]
        for change in ({"impedances": [0] * 12}, {"impedances": [100] * 11}, {"impedances": [1.5] * 12},
                       {"age": 17}, {"height_cm": float("nan")}, {"sex": 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                calculate(**{**inputs, **change})


class CompositionTest(unittest.TestCase):
    sample = REFERENCE[0]["inputs"]["impedances"]

    def test_impedances_from_bluetooth_or_mi_home_reports(self):
        bluetooth = {"Bluetooth": {"decoded": {"low_frequency": {str(i): v for i, v in enumerate(self.sample[:6], 1)},
                                               "high_frequency": {i: v for i, v in enumerate(self.sample[6:], 1)}}}}
        self.assertEqual(composition.impedances(bluetooth), self.sample)
        # 66 parts: header and figures, the twelve impedances at 51-62, then account, serial and time.
        raw = ["2", "0", "70.0"] + ["0"] * 48 + [str(v) for v in self.sample] + ["0", "42", "1700000000000"]
        self.assertEqual(composition.impedances({"MIoT": {"raw": "_".join(raw)}}), self.sample)
        self.assertIsNone(composition.impedances({"Report": {"lfz12": 0}}))  # weight only

    def test_member_figures_or_bmi_alone(self):
        metrics, parameters = composition.for_person(True, 35, 180, 80.0, self.sample)
        self.assertEqual(metrics["method"], "v432")
        self.assertEqual(metrics["lean_mass"], round(80.0 - metrics["fat_mass"], 1))
        self.assertIn("trunk_fat_mass", parameters)
        self.assertNotIn("left_upper_limb_muscle_mass_level", parameters)  # codes not checked against the scale
        self.assertEqual(composition.for_person(True, 16, 180, 80.0, self.sample), ({"weight": 80.0, "bmi": 24.7}, {}))
        self.assertEqual(composition.for_person(True, 35, 180, 80.0, None)[0], {"weight": 80.0, "bmi": 24.7})
        with patch.object(composition, "v432", None):  # the package was removed
            self.assertEqual(composition.for_person(True, 35, 180, 80.0, self.sample), ({"weight": 80.0, "bmi": 24.7}, {}))


if __name__ == "__main__":
    unittest.main()
