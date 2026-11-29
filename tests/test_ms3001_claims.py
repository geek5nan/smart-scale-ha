import unittest
from unittest.mock import AsyncMock

from custom_components.smart_scale.scales.xiaomi_ms3001.composition import IMPEDANCE, SDK_FIELDS
from custom_components.smart_scale.scales.xiaomi_ms3001.claims import claim, upload, upload_record
from custom_components.smart_scale.vendors.xiaomi.members import create_member, rename_member, remove_member

DEVICE_ID = "999"


class ClaimTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.row = {"id":42,"createTime":1000,"weight":42.7}
        for band in ("lfz","hfz"):
            for pair in ("12","13","14","23","24","34"):
                self.row[band+pair]=0
        self.queue = [self.row]
        self.device, self.history, self.calls = [], [], []
        self.saved = None
        self.timeout = False
        self.cascade = False

    def confirm(self):
        self.device=[dict(self.row, deviceId=DEVICE_ID, sn="serial", accountId=99)]
        self.history=[self.row]

    async def fetch(self, route, params):
        self.calls.append(route)
        if route=="claimList": return list(self.queue)
        if route=="list": return self.history
        if route=="pull": return self.device
        if route=="add":
            if self.timeout: raise TimeoutError
            self.assertEqual(len(params[0]["data"].split("_")),65)
            self.confirm()
        elif route=="deleteByDidAndCreateTime":
            self.assertEqual(params,[{"did":DEVICE_ID,"createTime":1000}])
            self.assertTrue(self.device and self.history)
            self.queue.clear()
            if self.cascade:
                self.device.clear()
                self.history.clear()
        else: self.fail(route)

    async def save(self,value):
        self.saved=value

    async def run_claim(self):
        return await claim(self.fetch, 123, {"id":"niece","name":"Niece"}, "99", 1000, "42",42.7,"serial",self.saved,self.save,wait=self.no_wait, device_id=DEVICE_ID)

    async def no_wait(self, seconds):
        pass

    async def unverified(self, device, history, message):
        """The claim stops before any cleanup when the two cloud views do not prove the same record."""
        self.device, self.history = device, history
        with self.assertRaisesRegex(ValueError, message):
            await self.run_claim()
        self.assertNotIn("deleteByDidAndCreateTime", self.calls)
        self.assertNotIn("add", self.calls)
        self.assertEqual(self.queue, [self.row])

    async def test_cleanup_needs_the_same_record_in_both_views(self):
        mine = dict(self.row, deviceId=DEVICE_ID, sn="serial", accountId=99)
        # Another scale's record for the same member, time and weight: a different record ID.
        await self.unverified([mine], [dict(self.row, id=77)], "no record with this report's ID")
        # Both: still ambiguous.
        self.calls.clear()
        await self.unverified([mine], [self.row, dict(self.row, id=77)], "other records at the same time")
        # The device report lacks the ID that would tie it to the member history.
        self.calls.clear()
        await self.unverified([{k: v for k, v in mine.items() if k != "id"}], [self.row], "no record ID")
        # Same ID, but the member row carries different impedance.
        self.calls.clear()
        await self.unverified([mine], [dict(self.row, lfz12=5)], "differs from the device report")

    async def test_a_view_lagging_behind_stops_the_claim(self):
        mine = dict(self.row, deviceId=DEVICE_ID, sn="serial", accountId=99)
        await self.unverified([mine], [], "do not agree yet")                       # member history not updated yet
        self.calls.clear()
        await self.unverified([dict(mine, deviceId="888")], [self.row], "do not agree yet")  # only another scale's report

    async def test_restore_cascade_and_retry(self):
        self.confirm()
        self.cascade = True
        result = await self.run_claim()
        self.assertFalse(result["added"])
        self.assertTrue(result["restored"])
        await self.run_claim()
        self.assertEqual(self.calls.count("add"), 1)
        self.assertEqual(self.calls.count("deleteByDidAndCreateTime"), 1)
        self.assertEqual((len(self.queue),len(self.device),len(self.history)), (0,1,1))

    async def test_ambiguous_restore(self):
        self.confirm()
        self.cascade = self.timeout = True
        with self.assertRaises(TimeoutError):
            await self.run_claim()
        self.assertEqual(self.saved["stage"], "restoring")
        with self.assertRaises(ValueError):
            await self.run_claim()
        self.assertEqual(self.calls.count("add"), 1)
        self.confirm()
        self.assertTrue((await self.run_claim())["restored"])

    async def test_preserve_rich_report_without_original(self):
        self.confirm()
        self.device[0]["heartRate"] = 75
        with self.assertRaises(ValueError):
            await self.run_claim()
        self.assertNotIn("deleteByDidAndCreateTime", self.calls)

    async def test_done_never_resurrects(self):
        self.confirm()
        await self.run_claim()
        self.device.clear()
        self.history.clear()
        with self.assertRaises(ValueError):
            await self.run_claim()
        self.assertNotIn("add", self.calls)

    async def test_existing_and_repeated(self):
        self.confirm()
        self.assertFalse((await self.run_claim())["added"])
        await self.run_claim()
        self.assertNotIn("add",self.calls)
        self.assertEqual(self.calls.count("deleteByDidAndCreateTime"),1)

    async def test_full_report_verified_before_cleanup(self):
        self.row.update({key: 12345 for key in IMPEDANCE}, heartRate=70)
        result = {"out_"+key: 12 for key in SDK_FIELDS}
        result.update({"out_"+part+kind+"_p":15 for part in ("la","ra","ll","rl","t") for kind in ("m","fm")})
        self.assertEqual(len(result),57)
        calculate = AsyncMock(return_value=result)
        original_fetch = self.fetch
        async def fetch(route, params):
            reply = await original_fetch(route, params)
            if route == "add":
                parts = params[0]["data"].split("_")
                self.assertEqual(parts[3:7], ["70", "12", "12", "12"])
                self.assertEqual(parts[51:63], ["12345"] * 12)
                self.device[0].update(bodyFatRate=99, bmi=12, muscleMass=12, fatMass=12)
            return reply
        async def run():
            return await claim(fetch, 123, {"id":"wife","name":"Member"}, "99",
                               1000, "42",42.7,"serial",self.saved,self.save,
                               wait=self.no_wait, calculate=calculate, device_id=DEVICE_ID)
        with self.assertRaisesRegex(ValueError, "bodyFatRate"):
            await run()
        self.assertTrue(self.queue)
        self.device[0]["bodyFatRate"] = 12
        self.assertTrue((await run())["member_verified"])
        self.assertTrue((await run())["queue_removed"])
        self.assertEqual(self.calls.count("add"), 1)
        calculate.assert_awaited_once()
        self.assertEqual(self.saved["sdk_report"],result)
        self.assertEqual(self.saved["final_report"],self.device[0])

    async def test_new(self):
        self.assertTrue((await self.run_claim())["added"])
        self.assertEqual(self.calls.count("add"),1)
        self.assertEqual(self.saved["source"], self.row)
        self.assertEqual(self.saved["stage"],"done")

    async def test_uncertain_write_fails_closed(self):
        self.timeout=True
        with self.assertRaises(TimeoutError): await self.run_claim()
        with self.assertRaises(ValueError): await self.run_claim()
        self.assertEqual(self.calls.count("add"),1)
        self.assertTrue(self.queue)

    async def test_conflicting_or_partial_report(self):
        self.confirm()
        self.device[0]["accountId"]=101
        with self.assertRaises(ValueError): await self.run_claim()
        self.device=[]
        with self.assertRaises(ValueError): await self.run_claim()
        self.assertNotIn("add",self.calls)
        self.assertTrue(self.queue)

    async def test_collision_in_queue(self):
        self.queue.append(dict(self.row,id=43))
        with self.assertRaises(ValueError): await self.run_claim()
        self.assertNotIn("add",self.calls)
        self.assertNotIn("deleteByDidAndCreateTime",self.calls)



class VirtualMemberTest(unittest.IsolatedAsyncioTestCase):
    profile = {"name":"Old name", "icon":"avatar", "sex":2, "birth":1234, "height":160, "weightTarget":55}

    def row(self, account="200", name="Old name"):
        return {**self.profile, "accountId":account, "type":2, "name":name}

    async def test_rename_preserves_fields_and_account(self):
        read = AsyncMock(side_effect=[[self.row()], [self.row(name="New name")]])
        fetch = AsyncMock()
        rows, account = await rename_member(fetch, read, "100", "200", "Old name", "New name")
        self.assertEqual((account,rows[0]["name"]), ("200","New name"))
        fetch.assert_awaited_once_with("account/update", {**self.profile,"accountId":"200","name":"New name"})

    async def test_owner_and_stale_choice(self):
        fetch = AsyncMock()
        for row in (self.row("100"), self.row(name="Renamed later")):
            with self.assertRaises(ValueError):
                await rename_member(fetch, AsyncMock(return_value=[row]), "100", str(row["accountId"]), "Old name","New name")
        fetch.assert_not_awaited()

    async def test_add_and_idempotent_retry(self):
        fetch = AsyncMock(return_value={"accountId":"201"})
        read = AsyncMock(side_effect=[[],[self.row("201")],[self.row("201")]])
        receipts = {}
        for _ in range(2):
            _, account = await create_member(fetch,read,"100",self.profile,receipts,AsyncMock())
            self.assertEqual(account,"201")
        self.assertEqual(fetch.await_count,1)
        self.assertEqual(receipts,{})

    async def test_uncertain_create_never_reposts(self):
        fetch = AsyncMock(side_effect=TimeoutError())
        receipts = {}
        with self.assertRaises(TimeoutError):
            await create_member(fetch,AsyncMock(return_value=[]),"100",self.profile,receipts,AsyncMock())
        with self.assertRaises(ValueError):
            await create_member(fetch,AsyncMock(return_value=[]),"100",self.profile,receipts,AsyncMock(),AsyncMock())
        self.assertEqual(fetch.await_count,1)

    async def test_remove_confirms_absence(self):
        fetch = AsyncMock()
        _,account = await remove_member(fetch,AsyncMock(side_effect=[[self.row()],[]]),"100","200","Old name")
        self.assertEqual(account,"200")
        fetch.assert_awaited_once_with("account/remove",{"accountId":"200"})

    def test_distinguish_full_from_missing_impedances(self):
        source = {band+pair:100 for band in ("lfz","hfz") for pair in ("12","13","14","23","24","34")}
        with self.assertRaisesRegex(ValueError,"12 impedance"):
            upload_record("1","2",source,"serial", device_id=DEVICE_ID)
        del source["lfz12"]
        with self.assertRaisesRegex(ValueError,"no valid impedance"):
            upload_record("1","2",source,"serial", device_id=DEVICE_ID)


class UploadTest(unittest.IsolatedAsyncioTestCase):
    """A Bluetooth weighing Mi Fitness never got, uploaded as the member's record."""

    def setUp(self):
        self.source = {"createTime": 2000, "weight": 70.1, "heartRate": 77}
        self.source.update({k: 15000 + i for i, k in enumerate(IMPEDANCE)})
        self.device, self.history, self.added, self.journal = [], [], [], None
        self.calculated = {"out_" + k: 1.0 for k in SDK_FIELDS} | {"out_bfp": 25.5, "out_bmi": 22.1, "out_slm": 50.0, "out_bfm": 17.9}

    async def fetch(self, route, params):
        if route == "pull":
            return self.device
        if route == "list":
            return self.history
        if route == "add":
            self.added.append(params)
            row = dict(self.source, id=7, deviceId=DEVICE_ID, sn="serial", accountId=99, bodyFatRate=25.5, bmi=22.1,
                       muscleMass=50.0, fatMass=17.9)
            self.device, self.history = [row], [{"id": 7, "createTime": 2000, "weight": 70.1}]
            return 0
        self.fail(route)

    async def persist(self, value):
        self.journal = value

    async def do_upload(self):
        async def calculate(source):
            return self.calculated
        return await upload(self.fetch, 123, {"id": "niece"}, "99", self.source, "serial", self.journal, self.persist,
                            calculate=calculate, device_id=DEVICE_ID)

    async def test_uploads_once_and_reads_back(self):
        report = await self.do_upload()
        self.assertEqual(report["accountId"], 99)
        data = self.added[0][0]["data"].split("_")
        self.assertEqual((len(data), data[1], data[2], data[3], data[-2:]), (65, "123", "70.1", "77", ["99", "serial"]))
        self.assertEqual(self.journal["stage"], "done")
        await self.do_upload()  # already there: read back, nothing sent again
        self.assertEqual(len(self.added), 1)

    async def test_unconfirmed_upload_is_not_repeated(self):
        self.journal = {"kind": "upload", "account": "99", "weight": 70.1, "stage": "submitted"}
        with self.assertRaises(ValueError):
            await self.do_upload()
        self.assertEqual(self.added, [])

    async def test_a_claim_journal_is_not_overwritten(self):
        self.journal = {"account": "99", "weight": 70.1, "claim_id": "42", "stage": "done"}
        with self.assertRaises(ValueError):
            await self.do_upload()

