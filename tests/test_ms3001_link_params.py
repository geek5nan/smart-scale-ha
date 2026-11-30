"""The MS3001 session keeps a long supervision timeout on the link while connected."""
import asyncio
import unittest

from custom_components.smart_scale.scales.xiaomi_ms3001.ble_input import LINK_PARAMS, hold_link_params, session_outcome


class FakeClient:
    def __init__(self, connected_for=3, fail=False):
        self.calls = []
        self.left = connected_for
        self.fail = fail

    @property
    def is_connected(self):
        return self.left > 0

    async def set_connection_params(self, *params):
        self.calls.append(params)
        self.left -= 1
        if self.fail:
            raise RuntimeError("not supported")


class HoldLinkParamsTest(unittest.IsolatedAsyncioTestCase):
    async def test_reapplied_while_connected(self):
        client = FakeClient(connected_for=3)
        await hold_link_params(client, every=0)
        self.assertEqual(client.calls, [LINK_PARAMS] * 3)

    async def test_the_longest_timeout_with_the_interval_the_scale_asks_for(self):
        min_interval, max_interval, latency, timeout = LINK_PARAMS
        self.assertEqual((min_interval, max_interval, latency), (24, 24, 0))   # 30 ms, as the scale requests
        self.assertEqual(timeout, 3200)                                         # 32 s, the BLE maximum

    async def test_stops_quietly_when_the_proxy_refuses(self):
        client = FakeClient(connected_for=5, fail=True)
        await hold_link_params(client, every=0)
        self.assertEqual(len(client.calls), 1)

    async def test_a_client_without_the_api_is_left_alone(self):
        class Plain:
            is_connected = True
        await asyncio.wait_for(hold_link_params(Plain(), every=0), 1)


class SessionOutcomeTest(unittest.TestCase):
    def test_outcomes(self):
        self.assertEqual(session_outcome(1, True, None, True), "report")
        self.assertEqual(session_outcome(0, False, "BleakAbortedError", False), "connect_failed")
        self.assertEqual(session_outcome(0, True, "subscribe FE95/0052: BleakError", False), "error")
        self.assertEqual(session_outcome(0, True, None, True), "no_measurement")
        self.assertEqual(session_outcome(0, True, None, False), "link_lost")


if __name__ == "__main__":
    unittest.main()
