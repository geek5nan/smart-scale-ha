import json
import unittest

from custom_components.smart_scale.scales.xiaomi_ms3001.ble_history import assign_reports, save_event
from custom_components.smart_scale.scales.xiaomi_ms3001.ble_protocol.wire import blob, number
from custom_components.smart_scale.scales.xiaomi_ms3001.model import views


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


def report(owner, virtual, composition=True):
    body = number(4, 700)
    for tag, value in ((1, owner), (2, virtual)):
        if value is not None:
            body += blob(tag, number(1, value))
    if composition:
        impedances = b"".join(number(i, i * 10) for i in range(1, 7))
        body += blob(6, impedances) + blob(7, impedances) + blob(8, number(1, 200)) + number(9, 80)
    return number(1, 32) + number(2, 12) + blob(30, blob(12, body))


class HistoryMembersTest(unittest.TestCase):
    def setUp(self):
        self.archive = {"profiles": {}, "records": {}}
        self.directory = [{"id": "self", "name": "Me", "account_ids": ["10001"]},
                          {"id": "guest", "name": "Family", "account_ids": ["10002"]}]
        self.stamp = 1100000000000

    def save(self, packet):
        return save_event(self.archive, ("report", packet, self.stamp, self.stamp + 100),
                          "Asia/Singapore")

    def test_old_report_replay_and_restart(self):
        packet = report(10001, 0)
        self.save(packet)
        obs = self.archive["bluetooth"][str(self.stamp)]
        del obs["decoded"]["owner_uid"], obs["decoded"]["virtual_id"]
        self.assertTrue(assign_reports(self.archive, "10001", self.directory))
        self.assertEqual(obs["person"], "self")
        self.assertFalse(self.save(packet))
        self.archive = json.loads(json.dumps(self.archive))
        self.assertFalse(assign_reports(self.archive, None, []))
        self.assertEqual(views(self.archive)["history_index"][0], 1)
        self.assertEqual(views(self.archive)["self_full_report"][1]["record_count"], 1)

    def test_full_id_pair_and_weight_only(self):
        for owner, virtual, composition, expected in (
                (10001, 10002, True, "guest"), (20001, 10002, True, "unassigned"),
                (10001, 20002, True, "unassigned"), (10001, None, True, "unassigned"),
                (None, 0, True, "unassigned"), (10001, 0, False, "unassigned")):
            self.stamp += 1000
            self.save(report(owner, virtual, composition))
            assign_reports(self.archive, "10001", self.directory)
            self.assertEqual(self.archive["bluetooth"][str(self.stamp)]["person"], expected)
        self.assertEqual(views(self.archive)["history_index"][0], 6)

    def test_ambiguous_alias_and_cross_source_merge(self):
        self.save(report(10001, 10002))
        native_stamp = self.stamp - 1000
        parts = ["0"] * 66
        parts[:5] = ["2", "0", "70", "80", "20"]
        parts[51:63] = [str(i * 10) for i in range(1, 7)] * 2
        parts[-2:] = ["sample", str(native_stamp)]
        miot_record(self.archive, native_stamp, "_".join(parts), {"weight": 70})
        assign_reports(self.archive, "10001", self.directory)
        merged = views(self.archive)
        self.assertEqual(merged["history_index"][0], 1)
        self.assertIn("MIoT", merged["guest_full_report"][1])
        self.assertIn("Bluetooth", merged["guest_full_report"][1])
        conflict = self.directory + [{"id": "other", "name": "Other", "account_ids": ["10002"]}]
        assign_reports(self.archive, "10001", conflict)
        self.assertEqual(views(self.archive)["unassigned_full_report"][1]["record_count"], 1)
