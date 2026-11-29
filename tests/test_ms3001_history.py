"""Regression cases for identity, replay and reassignment in the single-scale archive."""
import json
import unittest

from custom_components.smart_scale.scales.xiaomi_ms3001.model import assign, stamp, views, update_profiles


def miot_record(archive, ms, raw, metrics, zone="Asia/Singapore"):
    """A record as the former Mi Home report input archived it; existing archives still hold these."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    if str(ms) in archive["records"]:
        return False
    time = datetime.fromtimestamp(ms / 1000, ZoneInfo(zone)).isoformat()
    archive["records"][str(ms)] = {
        "row": {"time": time, "person": "unassigned", "name": "Pending", "weight": metrics["weight"],
                "fat": metrics.get("body_fat_rate"), "pulse": metrics.get("bpm"), "can_check": True},
        "detail": {"Date": time, "Report": dict(metrics), "MIoT": {"raw": raw}, "ReportSource": "miot"}}
    return True


class MeasurementHistoryTest(unittest.TestCase):
    time = "2004-03-01T08:00:00+08:00"

    def setUp(self):
        self.ms = stamp(self.time)
        self.db = {
            "profiles": {"self": "Me", "unassigned": "Pending"},
            "records": {str(self.ms): {
                "row": {"time": self.time, "person": "self", "name": "Me", "weight": 72.6, "fat": 22.6, "pulse": 72},
                "detail": {"Date": self.time, "Report": {"weight": 72.6}, "NativeReport": {"sn": "42"}},
            }},
        }

    def measure(self, ms, sn="42"):
        parts = ["2", "0", "72.6"] + ["0"] * 61 + [sn, str(ms)]
        attrs = {"measured_ms": ms, "raw_body_composition": "_".join(parts),
                 "metrics": {"weight": 72.6, "body_fat_rate": 22.6}}
        return miot_record(self.db, ms, attrs["raw_body_composition"], attrs["metrics"])

    def test_existing_record_is_kept(self):
        self.assertFalse(self.measure(self.ms))
        self.assertEqual(views(self.db)["history_index"][0], 1)
        self.assertEqual(views(self.db)["self_full_report"][1]["record_count"], 1)

    def test_manual_claim_targets_only_selected_measurement(self):
        second = self.ms + 60000
        self.measure(second)
        self.measure(second + 60000)
        result = {"measured_ms": second, "person_id": "self", "member": "Me"}
        self.assertFalse(assign(self.db, dict(result, status="no_match")))
        self.assertEqual(views(self.db)["unassigned_full_report"][1]["record_count"], 2)
        self.assertTrue(assign(self.db, dict(result, status="confirmed")))
        self.assertFalse(assign(self.db, dict(result, status="confirmed")))
        state = views(json.loads(json.dumps(self.db)))
        self.assertEqual(state["history_index"][0], 3)
        self.assertEqual(state["self_full_report"][1]["record_count"], 2)
        self.assertEqual(state["unassigned_full_report"][1]["record_count"], 1)
        self.assertTrue(assign(self.db, dict(result, status="confirmed", person_id="other", member="Someone else")))
        self.assertEqual(views(self.db)["self_full_report"][1]["record_count"], 1)

    def test_cloud_queue_only_measurement_is_archived_once(self):
        ms = self.ms + 1000
        result = {"status":"confirmed", "measured_ms":ms, "member":"Niece", "person_id":"niece",
                  "device_verified":True, "member_verified":True, "weight":42.7}
        self.assertTrue(assign(self.db, result))
        self.assertFalse(assign(self.db, result))
        self.assertEqual(views(self.db)["history_index"][0], 2)
        self.assertEqual(views(self.db)["niece_full_report"][1]["record_count"], 1)

    def test_claim_adds_verified_composition_to_same_personal_record(self):
        ms = self.ms + 1000
        result = {"status":"confirmed", "measured_ms":ms, "member":"Member", "person_id":"wife",
                  "device_verified":True, "member_verified":True, "weight":74.6}
        assign(self.db, result)
        result["composition"] = {"bodyFatRate":27.6, "bmi":22.8, "muscleMass":41.8, "fatMass":19.6}
        self.assertTrue(assign(self.db, result))
        self.assertFalse(assign(self.db, result))
        view = views(self.db)["wife_full_report"][1]
        self.assertEqual(view["Report"]["body_fat_rate"], 27.6)
        self.assertEqual(view["record_count"], 1)

    def test_rename_preserves_history_and_empty_new_member(self):
        new = [{"id":"self","name":"New name"}, {"id":"mi_new","name":"New name"}]
        before = list(self.db["records"])
        self.assertTrue(update_profiles(self.db, new))
        self.assertFalse(update_profiles(self.db, new))
        state = views(self.db)
        self.assertEqual(state["history_2004_03"][1]["rows"][0]["name"], "New name")
        self.assertEqual(state["self_full_report"][1]["record_count"], 1)
        self.assertEqual(state["mi_new_full_report"][1]["record_count"], 0)
        self.assertEqual(list(self.db["records"]), before)
