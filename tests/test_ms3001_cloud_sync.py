"""Merging Mi Fitness records the phone app took into the MS3001 archive."""
import asyncio
import unittest

from custom_components.smart_scale.scales.xiaomi_ms3001 import cloud_sync
from custom_components.smart_scale.scales.xiaomi_ms3001.composition import IMPEDANCE
from custom_components.smart_scale.scales.xiaomi_ms3001.model import PENDING

ZONE = "Asia/Shanghai"
SEEN = [16200, 15000, 15100, 15200, 15300, 14000, 13000, 12900, 12800, 12700, 12600, 12500]
OTHER = [15500, 15001, 15101, 15201, 15301, 14001, 13001, 12901, 12801, 12701, 12601, 12555]
DIRECTORY = [{"id": "mi_alex", "name": "Me", "account_ids": ["10000001"]}]
T = 1_795_880_000_000  # milliseconds


def cloud(ms, weight, values=None, account=10000001, fat=30.2, **extra):
    row = {"id": ms, "createTime": ms, "weight": weight, "userId": 10000001, "accountId": account,
           "bodyFatRate": fat if values else 0.0, "heartRate": 94 if values else 0, "sn": "7", "deviceId": "753"}
    row.update({k: v for k, v in zip(IMPEDANCE, values or [0] * 12)})
    return row | extra


def archive_with_bluetooth():
    groups = {"low_frequency": {str(i): v for i, v in enumerate(SEEN[:6], 1)},
              "high_frequency": {str(i): v for i, v in enumerate(SEEN[6:], 1)}}
    return {"profiles": {}, "records": {}, "bluetooth": {
        str(T): {"weight": 79.1, "kind": "report", "decoded": groups},
        str(T + 3_600_000): {"weight": 66.3, "kind": "lock", "decoded": {}},
    }}


class MergeTest(unittest.TestCase):
    def test_same_weighing_is_recognised_by_impedances_not_time(self):
        archive = archive_with_bluetooth()
        # The app uploaded the Bluetooth weighing six minutes later, with another heart rate.
        copy = cloud(T + 364_000, 79.1, SEEN)
        self.assertEqual(cloud_sync.merge(archive, [copy], DIRECTORY, ZONE), 1)  # only marked, not added
        self.assertEqual(archive["records"], {})
        self.assertEqual(archive["bluetooth"][str(T)]["cloud_id"], copy["id"])  # so it is never uploaded
        self.assertEqual(cloud_sync.merge(archive, [copy], DIRECTORY, ZONE), 0)

    def test_missed_weighing_is_added_for_its_member(self):
        archive = archive_with_bluetooth()
        self.assertEqual(cloud_sync.merge(archive, [cloud(T - 86_400_000, 77.8, OTHER, fat=23.9)], DIRECTORY, ZONE), 1)
        record = archive["records"][str(T - 86_400_000)]
        self.assertEqual((record["row"]["person"], record["row"]["fat"], record["detail"]["ReportSource"]),
                         ("mi_alex", 23.9, "cloud"))
        self.assertEqual(record["detail"]["NativeReport"]["lfz12"], 15500)
        self.assertEqual(cloud_sync.merge(archive, [cloud(T - 86_400_000, 77.8, OTHER, fat=23.9)], DIRECTORY, ZONE), 0)

    def test_pending_then_claimed(self):
        archive = archive_with_bluetooth()
        pending = {**cloud(T + 7_200_000, 70.1, OTHER), "_pending": True}
        del pending["accountId"], pending["userId"]
        self.assertEqual(cloud_sync.merge(archive, [pending], DIRECTORY, ZONE), 1)
        record = archive["records"][str(T + 7_200_000)]
        self.assertEqual((record["row"]["person"], "PendingClaim" in record["detail"]), (PENDING, True))
        # Claimed in the app: the same creation time comes back as the member's record.
        self.assertEqual(cloud_sync.merge(archive, [cloud(T + 7_200_000, 70.1, OTHER)], DIRECTORY, ZONE), 1)
        self.assertEqual(record["row"]["person"], "mi_alex")

    def test_figures_under_report_names(self):
        params = cloud_sync.parameters({"bodyFatRate": 30.2, "trunkFatMassLevel": 1, "accountId": 1, "sn": "7"})
        self.assertEqual(params, {"body_fat_rate": 30.2, "trunk_fat_mass_level": 1})


class CorrelationTest(unittest.TestCase):
    """One logical weighing per pair of Bluetooth and Mi Fitness observations, in either arrival order."""

    def report(self, ms, kg=79.1, values=SEEN):
        decoded = {"low_frequency": {str(i): v for i, v in enumerate(values[:6], 1)},
                   "high_frequency": {str(i): v for i, v in enumerate(values[6:], 1)},
                   "heart_rate_bpm": 77, "body_fat_percent": 24.6}
        return {"weight": kg, "kind": "report", "decoded": decoded, "time": f"t{ms}", "received": ms + 1000}

    def lock(self, ms, kg=66.3):
        return {"weight": kg, "kind": "lock", "decoded": {}, "time": f"t{ms}", "received": ms + 1000}

    def deliver(self, archive, *, ble=None, cloud_rows=None):
        """What the archive's ingest does: save, merge, correlate; then a reload."""
        import json
        for key, observation in (ble or {}).items():
            # save_event keeps an observation it already holds (same lock, same raw report)
            archive.setdefault("bluetooth", {}).setdefault(key, json.loads(json.dumps(observation)))
        if cloud_rows:
            cloud_sync.merge(archive, cloud_rows, DIRECTORY, ZONE)
        cloud_sync.correlate(archive)
        return json.loads(json.dumps(archive))

    def visible(self, archive):
        from custom_components.smart_scale.scales.xiaomi_ms3001.ble_history import history_rows
        return dict(history_rows(archive)) if archive.get("bluetooth") else dict(archive["records"])

    def test_distinct_cloud_ids_at_equal_weight(self):
        archive = self.deliver({"profiles": {}, "records": {}},
                               cloud_rows=[cloud(T, 66.3), cloud(T + 180_000, 66.3)])
        self.assertEqual(sorted(self.visible(archive)), [str(T), str(T + 180_000)])

    def test_either_order_gives_one_weighing_with_both_reports(self):
        cases = {
            "full report": ({str(T): self.report(T)}, cloud(T + 364_000, 79.1, SEEN)),
            "weight only": ({str(T): self.lock(T)}, cloud(T + 300_000, 66.3)),
        }
        for name, (ble, row) in cases.items():
            for order in ("bluetooth first", "cloud first"):
                with self.subTest(name, order=order):
                    archive = {"profiles": {}, "records": {}}
                    steps = [dict(ble=ble), dict(cloud_rows=[row])]
                    for step in (steps if order == "bluetooth first" else steps[::-1]):
                        archive = self.deliver(archive, **step)
                    before = self.visible(archive)
                    # Delivered again, then reloaded: still the same single weighing.
                    archive = self.deliver(self.deliver(archive, cloud_rows=[row]), ble=ble)
                    after = self.visible(archive)
                    self.assertEqual(len(after), 1)
                    self.assertEqual(after, before)
                    (key, record), = after.items()
                    self.assertEqual(key, str(T) if order == "bluetooth first" else str(row["createTime"]))
                    self.assertIn("Bluetooth", record["detail"])
                    self.assertEqual(record["detail"]["NativeReport"]["id"], row["id"])

    def test_ambiguous_weight_only_keeps_every_observation(self):
        ble = {str(T): self.lock(T), str(T + 120_000): self.lock(T + 120_000)}
        row = cloud(T + 60_000, 66.3)
        for order in ("bluetooth first", "cloud first"):
            with self.subTest(order=order):
                archive = {"profiles": {}, "records": {}}
                steps = [dict(ble=ble), dict(cloud_rows=[row])]
                for step in (steps if order == "bluetooth first" else steps[::-1]):
                    archive = self.deliver(archive, **step)
                self.assertEqual(len(self.visible(archive)), 3)

    def test_assignment_on_a_merged_key_still_counts(self):
        from unittest.mock import MagicMock
        from custom_components.smart_scale.scales.xiaomi_ms3001.household import _resolve
        # Before this release both copies were listed and the Bluetooth one was assigned.
        archive = {"profiles": {}, "records": {}}
        archive = self.deliver(archive, cloud_rows=[cloud(T + 364_000, 79.1, SEEN, account=10000009)])
        archive["bluetooth"] = {str(T): self.report(T)}
        archive = self.deliver(archive)
        (key, record), = self.visible(archive).items()
        self.assertEqual((key, record["detail"]["Aliases"]), (str(T + 364_000), [str(T)]))
        people = MagicMock(get=lambda pid: {"name": pid} if pid == "alex" else None)
        self.assertEqual(_resolve(None, people, key, record, {}, {}, {"ms3001:" + str(T): "alex"}), ("alex", "ha"))


class UploadCandidatesTest(unittest.TestCase):
    def test_only_new_unshared_reports(self):
        archive = archive_with_bluetooth()
        archive["bluetooth"][str(T)]["decoded"]["heart_rate_bpm"] = 77
        (key, observation), = cloud_sync.upload_candidates(archive, T - 1)  # the weight-only lock is skipped
        source = cloud_sync.upload_source(key, observation)
        self.assertEqual((source["createTime"], source["weight"], source["heartRate"], source["lfz12"], source["hfz34"]),
                         (T, 79.1, 77, SEEN[0], SEEN[-1]))
        self.assertEqual(cloud_sync.upload_candidates(archive, T + 1), [])  # measured before the switch
        for marker in ("cloud_id", "uploaded"):
            changed = archive_with_bluetooth()
            changed["bluetooth"][str(T)][marker] = 1
            self.assertEqual(cloud_sync.upload_candidates(changed, T - 1), [])


class ReadTest(unittest.TestCase):
    def test_pages_back_until_the_last_sync(self):
        rows = [{"createTime": T - i * 3_600_000} for i in range(120)]
        asked = []

        async def fetch(route, params):
            asked.append(params["createTime"])
            older = [r for r in rows if r["createTime"] < params["createTime"]]
            return older[:cloud_sync.PAGE_SIZE]

        since = T - 70 * 3_600_000
        found = asyncio.run(cloud_sync.read(fetch, 1, "753", since, T + 1))
        self.assertEqual(len(found), 71)
        self.assertEqual(len(asked), 2)  # the second page already reaches past `since`


if __name__ == "__main__":
    unittest.main()
