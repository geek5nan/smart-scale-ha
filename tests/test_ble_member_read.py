import asyncio
import struct
import unittest
from unittest.mock import Mock

from cryptography.hazmat.primitives.ciphers.aead import AESCCM

from custom_components.smart_scale.scales.xiaomi_ms3001.ble_members import MemberQuery
from custom_components.smart_scale.scales.xiaomi_ms3001.ble_protocol.session import Reader
from custom_components.smart_scale.scales.xiaomi_ms3001.ble_protocol.wire import blob, number


class MemberWireTest(unittest.TestCase):
    def test_only_list_command_and_distinct_counters(self):
        writes = []
        reader = Reader(("123", bytes(16), True, ""), lambda *args: writes.append(args))
        with self.assertRaises(ValueError):
            reader.request_members()
        reader.step, reader.keys = "ready", bytes(range(64))
        for counter in (1, 2):
            reader.request_members()
            ch, packet = writes.pop()
            self.assertEqual(ch, "0052")
            self.assertEqual(packet[:6], bytes((0, 0, 2, 1)) + struct.pack("<H", counter))
            nonce = reader.keys[36:40] + bytes(4) + struct.pack("<I", counter)
            plain = AESCCM(reader.keys[16:32], tag_length=4).decrypt(nonce, packet[6:], None)
            self.assertEqual(plain, bytes((8, 32, 16, 17)))

    def test_account_and_virtual_member_are_separate(self):
        seen = []
        reader = Reader(("123", bytes(16), True, ""), lambda *_: None,
                        on_member=lambda *pair: seen.append(pair))
        reader.step, reader.keys = "ready", bytes(range(64))
        for virtual in (0, 5678):
            identity = blob(1, number(1, 123)) + blob(2, number(1, virtual))
            body = number(1, 32) + number(2, 17) + blob(30, blob(17, blob(1, identity)))
            encrypted = AESCCM(reader.keys[:16], tag_length=4).encrypt(reader.keys[32:36] + bytes(8), body, None)
            reader.payload("0051", 1, encrypted)
        self.assertEqual(seen, [(123, 0), (123, 5678)])


class MemberReadTest(unittest.IsolatedAsyncioTestCase):
    async def test_on_demand_query_shares_connection_and_deduplicates(self):
        query = MemberQuery("123")
        reader = Mock(step="ready")
        query.send_if_requested(reader)
        reader.request_members.assert_not_called()
        query.wake = lambda: query.send_if_requested(reader)
        task = asyncio.create_task(query.read(None))
        await query.sent.wait()
        query.send_if_requested(reader)
        reader.request_members.assert_called_once()
        query.member(123, 0)
        query.member(123, 0)
        query.member(123, 789)
        query.detach()
        reply = await task
        self.assertEqual(reply["status"], "members_observed")
        self.assertEqual([m["is_owner"] for m in reply["members"]], [True, False])
        self.assertIsNone(query.pending)

    async def test_no_member_response_is_inconclusive(self):
        query = MemberQuery("123")
        reader = Mock(step="ready")
        task = asyncio.create_task(query.read(None))
        await asyncio.sleep(0)
        query.send_if_requested(reader)
        query.detach()
        reply = await task
        self.assertEqual(reply["status"], "no_member_reply")
