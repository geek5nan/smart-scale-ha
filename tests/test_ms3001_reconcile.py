import base64
import json
import unittest
from unittest.mock import AsyncMock

from custom_components.smart_scale.vendors.xiaomi.fitness import (
    b64, crypt, decode_response, member_directory, pending_rows, request_form,
)

DEVICE_ID = "999"


class PendingQueueTest(unittest.IsolatedAsyncioTestCase):
    async def test_pages_until_short_and_dedupes(self):
        first = [{"id": i, "weight": 41, "createTime": i} for i in range(1, 61)]
        fetch = AsyncMock(side_effect=[first, [first[-1], {"id": 61, "weight": 41, "createTime": 61}]])
        rows = await pending_rows(fetch, DEVICE_ID)
        self.assertEqual(len(rows), 61)
        self.assertEqual([call.args[1]["page"] for call in fetch.await_args_list], [1, 2])

    async def test_changed_row_on_repeat_is_rejected(self):
        first = [{"id": i, "weight": 41, "createTime": i} for i in range(1, 61)]
        fetch = AsyncMock(side_effect=[first, [{"id": 60, "weight": 42, "createTime": 60}]])
        with self.assertRaises(ValueError):
            await pending_rows(fetch, DEVICE_ID)


class MemberDirectoryTest(unittest.TestCase):
    def test_add_rename_same_name_and_remove(self):
        legacy = [{"id": "niece", "name": "Old name", "account_ids": ["200"]},
                  {"id": "self", "name": "", "account_ids": ["100"]}]
        rows = [{"accountId": 100, "name": "", "type": 1},
                {"accountId": 200, "name": "New nickname", "type": 2},
                {"accountId": 300, "name": "New nickname", "type": 2}]
        members = member_directory(rows, legacy, "100")
        self.assertEqual(members[0], legacy[1])
        self.assertEqual((members[1]["id"], members[1]["name"]), ("niece", "New nickname"))
        new_id = members[2]["id"]
        self.assertNotEqual(new_id, "niece")
        changed = member_directory([dict(rows[2], name="Renamed member")], legacy, "100")
        self.assertEqual([p["id"] for p in changed], [new_id])
        with self.assertRaises(ValueError):
            member_directory(rows + [rows[1]], legacy, "100")

    def test_directory_uses_account_endpoint_and_result(self):
        form, key = request_form({"ssecurity": b64(bytes(32))}, "account/list", {"uid":100,"did":DEVICE_ID})
        payload = json.loads(crypt(key, base64.b64decode(form["data"])))
        self.assertEqual(payload["eco_api"], "eco/scale/account/list")
        rows = [{"accountId": "100", "name":"Me"}]
        raw = json.dumps({"code":0, "result":{"resp":json.dumps({"code":0,"result":rows})}})
        self.assertEqual(decode_response(b64(crypt(key,raw.encode())),key,"account/list"),rows)
