"""Drive one FG2508WB weighing with a fake Bluetooth client, frames in the order the scale sends them."""
import asyncio
import unittest
from unittest.mock import patch

from custom_components.smart_scale.core.bodycomp import Profile
from custom_components.smart_scale.scales.afu_fg2508wb import session
from custom_components.smart_scale.scales.afu_fg2508wb.session import Collector, NOTIFY, WRITE

from afu_frames import MEASURED, SKIPPED, STORED, weight


class FakeClient:
    def __init__(self, reply, on_disconnect):
        self.reply, self.on_disconnect = reply, on_disconnect
        self.writes = []

    async def start_notify(self, uuid, callback):
        assert uuid == NOTIFY
        self.callback = callback
        loop = asyncio.get_running_loop()
        for i, frame in enumerate([STORED] + [weight(g, False) for g in (81100, 78200, 78500)]
                                  + [weight(78400, True), weight(78400, True)]):
            loop.call_later(0.001 * (i + 1), callback, None, frame)

    async def write_gatt_char(self, uuid, data, response):
        assert uuid == WRITE and response is False
        self.writes.append(bytes(data))
        if self.reply is not None:
            asyncio.get_running_loop().call_later(0.005, self.callback, None, self.reply)

    async def disconnect(self):
        pass


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def weigh(self, reply, profile=Profile(True, 42, 172)):
        done, locks, chosen = [], [], []

        async def on_done(weighing, context):
            done.append((weighing, context))

        def choose(kg):
            chosen.append(kg)
            return profile, "ctx"

        collector = Collector(None, "02:00:00:00:00:01", choose=choose, on_lock=locks.append, on_done=on_done)
        clients = []

        async def connect(_cls, _device, _name, disconnected_callback, max_attempts):
            clients.append(FakeClient(reply, disconnected_callback))
            return clients[0]

        with patch.object(session, "IMPEDANCE_WAIT_S", 0.2):
            await collector.weigh(object(), connect=connect)
        return clients[0], done, locks, chosen

    async def test_profile_at_lock_then_impedance(self):
        client, done, locks, chosen = await self.weigh(MEASURED)
        self.assertEqual(chosen, [78.4])
        self.assertEqual(len(locks), 1)
        packet = client.writes[0]
        self.assertEqual((packet[9], packet[12], packet[13], packet[16]), (172, 42, 1, 0x03))
        weighing, context = done[0]
        self.assertEqual((weighing.weight_kg, weighing.impedance, weighing.battery, context),
                         (78.4, [520, 470], 100, "ctx"))

    async def test_unknown_profile_is_written_when_nobody_matches(self):
        client, *_ = await self.weigh(MEASURED, profile=session.UNKNOWN)
        self.assertEqual((client.writes[0][9], client.writes[0][12], client.writes[0][13]), (140, 80, 2))

    async def test_skipped_or_missing_impedance_keeps_the_weight(self):
        for reply in (SKIPPED, None):
            _, done, *_ = await self.weigh(reply)
            self.assertEqual((done[0][0].weight_kg, done[0][0].impedance), (78.4, None))


class SlowClient(FakeClient):
    """Someone steps on late: frames keep coming for longer than the idle limit."""

    async def start_notify(self, uuid, callback):
        self.callback = callback
        loop = asyncio.get_running_loop()
        frames = [weight(g, False) for g in (50000, 75000, 78200, 78500, 78300)] + [weight(78400, True)]
        for i, frame in enumerate(frames):
            loop.call_later(0.03 * (i + 1), callback, None, frame)


class SilentClient(FakeClient):
    async def start_notify(self, uuid, callback):
        self.callback = callback


class IdleTest(SessionTest):
    async def run_with(self, client_cls):
        done = []

        async def on_done(weighing, context):
            done.append(weighing)

        collector = Collector(None, "x", choose=lambda kg: (Profile(True, 42, 172), None),
                              on_lock=lambda w: None, on_done=on_done)

        async def connect(_cls, _device, _name, disconnected_callback, max_attempts):
            return client_cls(MEASURED, disconnected_callback)

        with patch.object(session, "IDLE_S", 0.05), patch.object(session, "IMPEDANCE_WAIT_S", 0.2):
            await asyncio.wait_for(collector.weigh(object(), connect=connect), 2)
        return done

    async def test_frames_keep_the_session_open_past_the_idle_limit(self):
        done = await self.run_with(SlowClient)  # lock arrives at 0.18 s, idle limit is 0.05 s
        self.assertEqual((done[0].weight_kg, done[0].impedance), (78.4, [520, 470]))

    async def test_silent_connection_still_ends(self):
        self.assertEqual(await self.run_with(SilentClient), [])


class OnlineTest(unittest.TestCase):
    def test_connected_or_recently_advertising(self):
        from datetime import timedelta
        from homeassistant.util import dt
        collector = Collector(None, "02:00:00:00:00:01", choose=None, on_lock=None, on_done=None)
        now = dt.utcnow()
        self.assertFalse(collector.online(now))
        collector.last_seen = now - timedelta(seconds=session.OFFLINE_AFTER_S - 1)
        self.assertTrue(collector.online(now))
        collector.last_seen = now - timedelta(seconds=session.OFFLINE_AFTER_S + 1)
        self.assertFalse(collector.online(now))
        collector.connected = True
        self.assertTrue(collector.online(now))

    def test_session_reports_connection_changes(self):
        statuses = []
        collector = Collector(None, "02:00:00:00:00:01", choose=lambda kg: (Profile(True, 42, 172), None),
                              on_lock=lambda w: None, on_done=None,
                              on_status=lambda: statuses.append(collector.connected))

        async def on_done(*_):
            pass

        collector.on_done = on_done

        async def connect(_cls, _device, _name, disconnected_callback, max_attempts):
            return FakeClient(MEASURED, disconnected_callback)

        async def run():
            with patch.object(session, "IMPEDANCE_WAIT_S", 0.2):
                await collector.weigh(object(), connect=connect)

        asyncio.run(run())
        self.assertEqual(statuses, [True, False])
        self.assertTrue(collector.online())


class FailureTest(SessionTest):
    async def test_unusable_member_profile_falls_back_but_keeps_the_match(self):
        client, done, *_ = await self.weigh(MEASURED, profile=Profile(True, 0, 180))
        self.assertEqual((client.writes[0][9], client.writes[0][12]), (140, 80))
        self.assertEqual((done[0][0].weight_kg, done[0][1]), (78.4, "ctx"))

    async def test_failed_write_still_records_the_weight(self):
        from bleak.exc import BleakError

        async def broken(self, uuid, data, response):
            raise BleakError("disconnected")

        with patch.object(FakeClient, "write_gatt_char", broken), self.assertRaises(BleakError):
            await self.weigh(MEASURED)
        done = []
        collector = Collector(None, "x", choose=lambda kg: (Profile(True, 42, 172), "ctx"),
                              on_lock=lambda w: None, on_done=None)

        async def on_done(weighing, context):
            done.append((weighing.weight_kg, weighing.impedance, context))

        collector.on_done = on_done

        async def connect(_cls, _device, _name, disconnected_callback, max_attempts):
            return FakeClient(MEASURED, disconnected_callback)

        with patch.object(FakeClient, "write_gatt_char", broken), self.assertRaises(BleakError):
            await collector.weigh(object(), connect=connect)
        self.assertEqual(done, [(78.4, None, "ctx")])
