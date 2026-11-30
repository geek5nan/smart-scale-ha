"""When an MS3001 advertisement starts a Bluetooth session.

The scale advertises about twice a second while someone is on it and repeats the
same advertisement at every wake, so HA's change-driven callback can stay silent
for a weighing that follows the last one within minutes.
"""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.smart_scale.scales.xiaomi_ms3001 import ble_input
from custom_components.smart_scale.scales.xiaomi_ms3001.ble_input import MAX_ATTEMPTS, RETRY_S, WAKE_GAP_S, Wake
from custom_components.smart_scale.scales.xiaomi_ms3001.history import DOMAIN as HISTORY

MAC = "02:00:00:00:00:01"
FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"


def advert(mac=MAC, rssi=-60):
    reversed_mac = bytes.fromhex(mac.replace(":", ""))[::-1]
    return SimpleNamespace(address=mac, rssi=rssi, connectable=True,
                           service_data={FE95: bytes.fromhex("1059ee2500") + reversed_mac})


class WakeTest(unittest.TestCase):
    def test_first_packet_and_each_later_wake_start_one_session(self):
        wake = Wake()
        self.assertTrue(wake.advert(0))
        wake.ended(5, failed=False)
        self.assertFalse(wake.advert(5.4))   # still awake after the session: no second session
        self.assertFalse(wake.advert(5.9))
        self.assertTrue(wake.advert(5.9 + WAKE_GAP_S + 1))   # slept, then the same advertisement again

    def test_packets_during_a_session_do_not_count_as_a_wake(self):
        wake = Wake()
        self.assertTrue(wake.advert(0))
        for t in range(1, 60):
            wake.seen(t)
        wake.ended(60, failed=False)
        self.assertFalse(wake.advert(61))

    def test_a_failed_session_is_retried_while_the_scale_stays_awake(self):
        wake = Wake()
        starts = []
        t = 0.0
        while t < 120:
            if wake.advert(t):
                starts.append(t)
                wake.ended(t + 4, failed=True)   # e.g. the connection could not be established
                t += 4
            t += 0.5
        self.assertEqual(len(starts), MAX_ATTEMPTS)
        self.assertTrue(all(b - a >= RETRY_S for a, b in zip(starts, starts[1:])))

    def test_no_route_yet_is_not_an_attempt(self):
        wake = Wake()
        self.assertTrue(wake.advert(0))
        wake.postpone(0)
        self.assertFalse(wake.advert(0.5))
        self.assertTrue(wake.advert(1.0))
        self.assertEqual(wake.attempts, 1)


class SetupTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clock = 0.0
        self.sessions = []
        self.ending = "report"
        self.release = asyncio.Event()
        self.callbacks = {}
        self.hass = SimpleNamespace(loop=SimpleNamespace(time=lambda: self.clock), data={HISTORY: {}})
        self.entry = SimpleNamespace(data={}, unique_id="legacy", async_on_unload=lambda fn: None,
                                     async_create_background_task=lambda hass, coro, name: asyncio.ensure_future(coro))

        async def collect(device, binding, ingest, members, on_battery=None, on_connected=None):
            self.sessions.append(self.clock)
            self.status_when_started = dict(self.status())
            on_connected()
            await self.release.wait()
            if self.ending == "idle":        # authenticated, then nobody weighed before the timeout
                raise ble_input.SessionError("wait during ready: TimeoutError")
            if self.ending == "report":
                await ingest(ble=("report",))
            # "dropped": the link closed before any report

        async def ingest(**event):
            pass

        patches = [
            patch.object(ble_input, "collect", collect),
            patch.object(ble_input, "register", lambda *a, **k: None),
            patch.object(ble_input, "async_dispatcher_send", lambda *a: None),
            patch.object(ble_input.bluetooth, "async_ble_device_from_address", lambda hass, address, connectable: object()),
            patch.object(ble_input.bluetooth, "async_register_advertisement_callback",
                         lambda hass, cb, address: self.callbacks.setdefault("every", (cb, address)) and (lambda: None)),
            patch.object(ble_input.bluetooth, "async_register_callback",
                         lambda hass, cb, matcher, mode: self.callbacks.setdefault("changes", cb) and (lambda: None)),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        ble_input.setup(self.hass, self.entry, ("1", "did", "key", MAC.lower()), ingest)

    async def asyncTearDown(self):
        await self.finish_session(self.clock)   # let a session still open end while the patches are active

    def status(self):
        return self.hass.data[HISTORY].get("bluetooth_status", {})

    async def packet(self, at):
        self.clock = at
        self.callbacks["every"][0](advert())
        await asyncio.sleep(0)

    async def finish_session(self, at):
        self.clock = at
        self.release.set()
        for _ in range(5):
            await asyncio.sleep(0)
        self.release = asyncio.Event()

    async def test_watches_every_packet_of_the_bound_address(self):
        self.assertEqual(self.callbacks["every"][1], MAC.upper())

    async def test_a_repeat_weighing_minutes_later_starts_a_new_session(self):
        await self.packet(0)
        await self.finish_session(20)
        await self.packet(20.4)        # still awake after the report: no second session
        await self.packet(200)         # stepped on again; the advertisement is identical
        self.assertEqual(self.sessions, [0, 200])

    async def test_connected_only_once_the_connection_is_open(self):
        await self.packet(0)
        self.assertNotIn("connected", self.status_when_started)
        self.assertTrue(self.status()["connected"])
        await self.finish_session(10)
        self.assertFalse(self.status()["connected"])
        self.assertEqual(self.status()["last_session"]["received"], 1)

    async def test_a_session_without_a_report_is_retried_quietly_while_the_scale_stays_awake(self):
        for ending in ("idle", "dropped"):
            with self.subTest(ending=ending):
                self.ending, self.sessions = ending, []
                start = self.clock + WAKE_GAP_S + 100      # a new wake
                await self.packet(start)
                with self.assertNoLogs(ble_input._LOG, "WARNING"):
                    await self.finish_session(start + 180)
                self.assertIsNone(self.status()["last_session"]["error"])
                await self.packet(start + 180.5)                 # still awake: wait for the retry pause
                await self.packet(start + 180 + RETRY_S)         # retried
                self.assertEqual(self.sessions, [start, start + 180 + RETRY_S])
                await self.finish_session(start + 200)

    async def test_a_session_with_a_report_is_not_retried(self):
        await self.packet(0)
        await self.finish_session(20)
        await self.packet(20 + RETRY_S)
        self.assertEqual(self.sessions, [0])

    async def test_unloading_during_a_session_ends_it_quietly(self):
        await self.packet(0)
        task = next(t for t in asyncio.all_tasks() if t is not asyncio.current_task())
        self.hass.data.pop(HISTORY)                      # what unloading the entry does
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(task.cancelled())

    async def test_ignores_other_scales(self):
        self.callbacks["changes"](advert(mac="02:00:00:00:00:02"), None)
        await asyncio.sleep(0)
        self.assertEqual(self.sessions, [])


if __name__ == "__main__":
    unittest.main()
