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
from custom_components.smart_scale.scales.xiaomi_ms3001.ble_input import (
    MAX_ATTEMPTS, RETRY_S, ROUND_PAUSE_S, ROUTE_POLL_S, ROUTE_WAIT_S, WAKE_GAP_S, Wake)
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
        while t < ROUND_PAUSE_S:
            if wake.advert(t):
                starts.append(t)
                wake.ended(t + 4, failed=True)   # e.g. the connection could not be established
                t += 4
            t += 0.5
        self.assertEqual(len(starts), MAX_ATTEMPTS)
        self.assertTrue(all(b - a >= RETRY_S for a, b in zip(starts, starts[1:])))

    def test_after_a_round_without_a_report_the_scale_gets_another_round(self):
        wake = Wake()
        starts = []
        t = 0.0
        while t < 2 * ROUND_PAUSE_S:
            if wake.advert(t):
                starts.append(t)
                wake.ended(t + 4, failed=True)
                t += 4
            t += 0.5
        self.assertGreater(len(starts), MAX_ATTEMPTS)
        first, second = starts[:MAX_ATTEMPTS], starts[MAX_ATTEMPTS]
        self.assertGreaterEqual(second - (first[-1] + 4), ROUND_PAUSE_S)

    def test_a_retry_is_due_only_after_the_scale_advertised_again(self):
        wake = Wake()
        self.assertTrue(wake.advert(0))
        wake.ended(4, failed=True)
        self.assertFalse(wake.due(4 + RETRY_S))          # nothing heard since: it may have slept
        self.assertFalse(wake.advert(5))                 # heard during the pause
        self.assertFalse(wake.due(4 + RETRY_S - 0.1))
        self.assertTrue(wake.due(4 + RETRY_S))
        self.assertFalse(wake.due(4 + RETRY_S))          # one start per retry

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
        self.timers = []
        self.routes = []   # lookups that find no route, from the next one on
        self.hass = SimpleNamespace(loop=SimpleNamespace(time=lambda: self.clock, call_later=self.call_later),
                                    data={HISTORY: {}})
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
            patch.object(ble_input.bluetooth, "async_ble_device_from_address", self.route),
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

    def route(self, hass, address, connectable):
        if self.routes and not self.routes.pop(0):
            return None
        return SimpleNamespace(address=address)

    def call_later(self, delay, fn, *args):
        timer = SimpleNamespace(at=self.clock + delay, run=lambda: fn(*args), cancelled=False)
        timer.cancel = lambda: setattr(timer, "cancelled", True)
        self.timers.append(timer)
        return timer

    async def advance(self, to):
        """Move the clock, firing the timers that come due on the way."""
        while due := sorted((t for t in self.timers if not t.cancelled and t.at <= to), key=lambda t: t.at):
            timer = due[0]
            self.timers.remove(timer)
            self.clock = timer.at
            timer.run()
            await asyncio.sleep(0)
        self.clock = to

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

    async def test_the_route_is_looked_up_again_without_waiting_for_a_packet(self):
        self.routes = [False, False]                     # HA records the route half a second later
        await self.packet(0)
        self.assertEqual(self.sessions, [])
        await self.advance(1)
        self.assertEqual(self.sessions, [2 * ROUTE_POLL_S])

    async def test_without_a_route_the_next_packet_tries_again(self):
        self.routes = [False] * 100
        await self.packet(0)
        await self.advance(ROUTE_WAIT_S + 1)
        self.assertEqual(self.sessions, [])
        self.routes = []
        await self.packet(ROUTE_WAIT_S + 1.5)
        self.assertEqual(self.sessions, [ROUTE_WAIT_S + 1.5])

    async def test_a_retry_starts_on_time_when_packets_are_sparse(self):
        self.ending = "dropped"
        await self.packet(0)
        await self.finish_session(3)
        await self.packet(4)                             # the only packet the proxy passes on for a while
        await self.advance(3 + RETRY_S)
        self.assertEqual(self.sessions, [0, 3 + RETRY_S])
        await self.finish_session(10)

    async def test_a_new_round_starts_on_time_after_the_pause(self):
        self.ending = "dropped"
        t = 0
        for _ in range(MAX_ATTEMPTS):                    # three sessions that drop before a report
            await self.packet(t)
            await self.finish_session(t + 3)
            await self.packet(t + 4)
            t += 3 + RETRY_S
            await self.advance(t)
        self.assertEqual(len(self.sessions), MAX_ATTEMPTS)
        last_end = self.clock - RETRY_S
        for at in range(int(last_end) + 5, int(last_end + ROUND_PAUSE_S), 5):
            await self.packet(at)                        # still advertising during the pause
        self.assertEqual(len(self.sessions), MAX_ATTEMPTS)
        await self.advance(last_end + ROUND_PAUSE_S)
        self.assertEqual(self.sessions[-1], last_end + ROUND_PAUSE_S)
        await self.finish_session(last_end + ROUND_PAUSE_S + 3)

    async def test_no_retry_when_the_scale_went_quiet(self):
        self.ending = "dropped"
        await self.packet(0)
        await self.finish_session(3)
        await self.advance(3 + RETRY_S + 1)
        self.assertEqual(self.sessions, [0])

    async def test_each_session_records_why_it_ended(self):
        cases = [("report", "report", 1), ("idle", "no_measurement", 0), ("dropped", "link_lost", 0)]
        start = 0
        for ending, outcome, received in cases:
            with self.subTest(ending=ending):
                self.ending = ending
                start += WAKE_GAP_S + 100                        # a new wake each time
                await self.packet(start)                         # wakes and connects at once
                await self.finish_session(start + 8)
                last = self.status()["last_session"]
                self.assertEqual((last["outcome"], last["received"], last["attempt"]), (outcome, received, 1))
                self.assertEqual((last["wait_s"], last["duration_s"]), (0.0, 8.0))
                for timer in self.timers:
                    timer.cancel()                         # no retry into the next case

    async def test_ignores_other_scales(self):
        self.callbacks["changes"](advert(mac="02:00:00:00:00:02"), None)
        await asyncio.sleep(0)
        self.assertEqual(self.sessions, [])


if __name__ == "__main__":
    unittest.main()
