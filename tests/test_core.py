import unittest
from datetime import date

from custom_components.smart_scale.core import bodycomp, matching
from custom_components.smart_scale.core.bodycomp import Profile

ADULT = Profile(male=True, age=42, height_cm=172)  # an invented person


class BodyCompositionTest(unittest.TestCase):
    def test_fatter_man_equation_by_hand(self):
        # Well above the blend band, Segal's fatter-man equation alone applies:
        # FFM = 14.52435 + 0.0008858 x 172^2 - 0.02999 x 480 + 0.42688 x 95 - 0.07002 x 42 = 63.95 kg
        result = bodycomp.estimate(ADULT, 95.0, 480)
        self.assertEqual((result["lean_mass"], result["fat_mass"], result["body_fat"]), (63.9, 31.1, 32.7))

    def test_more_impedance_means_more_fat(self):
        fats = [bodycomp.estimate(ADULT, 78.4, ohm)["body_fat"] for ohm in (420, 470, 520, 570)]
        self.assertEqual(fats, sorted(fats))

    def test_no_jump_between_lean_and_fat_equations(self):
        for profile, kg in ((ADULT, 70.0), (ADULT, 80.0), (Profile(False, 30, 165), 60.0)):
            previous = None
            for ohm in range(250, 800, 2):
                fat = 100 * (kg - bodycomp.segal_ffm(profile, kg, ohm)) / kg
                if previous is not None:
                    self.assertLess(abs(fat - previous), 0.3, msg=(profile, kg, ohm))
                previous = fat

    def test_derived_figures(self):
        result = bodycomp.estimate(ADULT, 78.4, 520)
        self.assertEqual(result["bmi"], 26.5)
        self.assertAlmostEqual(result["fat_mass"] + result["lean_mass"], 78.4, delta=0.11)
        self.assertAlmostEqual(result["basal_metabolism"], 370 + 21.6 * result["lean_mass"], delta=1.5)
        self.assertEqual(result["method"], bodycomp.METHOD)

    def test_children_and_missing_impedance_get_bmi_only(self):
        self.assertEqual(set(bodycomp.estimate(Profile(True, 12, 150), 40, 500)), {"bmi"})
        self.assertEqual(set(bodycomp.estimate(ADULT, 80, None)), {"bmi"})

    def test_impedance_quality(self):
        self.assertEqual(bodycomp.impedance_quality(520, 470, []), "ok")
        self.assertEqual(bodycomp.impedance_quality(380, 300, []), "suspicious")  # ratio 0.79
        self.assertEqual(bodycomp.impedance_quality(350, 317, [515, 512, 520, 525]), "suspicious")
        self.assertEqual(bodycomp.impedance_quality(540, 489, [515, 512, 520, 525]), "ok")
        # Standing sideways on the AFU: normal ratio, a third below two earlier readings.
        self.assertEqual(bodycomp.impedance_quality(350, 330, [520, 516]), "suspicious")
        self.assertEqual(bodycomp.impedance_quality(350, 330, [520]), "ok")  # one reading is no reference


class MatchingTest(unittest.TestCase):
    def test_closest_member_within_tolerance(self):
        found = matching.match(78.6, {"me": 78.4, "kid": 30.0})
        self.assertEqual((found.person, found.reason), ("me", "matched"))

    def test_tolerance_grows_with_time_since_the_reference(self):
        self.assertEqual(matching.match(66.0, {"v": (68.5, 3)}).reason, "too_far")  # within a week: 2 kg
        self.assertEqual(matching.match(66.0, {"v": (68.5, 21)}).person, "v")      # three weeks: 3 kg
        self.assertEqual(matching.tolerance(60.0, 365), 2.0 + matching.DRIFT_MAX_KG)
        self.assertEqual(matching.tolerance(60.0, None), 2.0)  # an entered weight does not drift

    def test_too_far_or_ambiguous_stays_pending(self):
        self.assertEqual(matching.match(70.0, {"me": 78.4}).reason, "too_far")
        self.assertEqual(matching.match(60.0, {"a": 59.8, "b": 60.5}).reason, "ambiguous")
        self.assertEqual(matching.match(60.0, {}).reason, "no_reference")

    def test_heavier_people_get_proportional_tolerance(self):
        self.assertEqual(matching.match(146.0, {"me": 150.0}).person, "me")


class PersonValidationTest(unittest.TestCase):
    def test_birth_year_and_month(self):
        from custom_components.smart_scale.core.people import age, clean
        base = {"male": True, "height_cm": 172, "reference_weight_kg": None}
        with self.assertRaises(ValueError):
            clean(base | {"birth_year": date.today().year})
        with self.assertRaises(ValueError):
            clean(base | {"birth_year": 1890})
        with self.assertRaises(ValueError):
            clean(base | {"birth_year": 1984, "birth_month": "13"})
        member = clean(base | {"birth_year": 1984, "birth_month": "12"})
        self.assertEqual((member["birth_year"], member["birth_month"]), (1984, 12))
        self.assertEqual(age(member, date(2026, 11, 28)), 41)
        self.assertEqual(age(member, date(2026, 12, 1)), 42)
        self.assertEqual(age({"birth_year": 1984, "birth_month": None}, date(2026, 6, 30)), 41)
        self.assertEqual(age({"birth_year": 1984, "birth_month": None}, date(2026, 7, 1)), 42)
