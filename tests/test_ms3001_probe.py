"""The read-only GATT probe at the start of an MS3001 session."""
import unittest
from types import SimpleNamespace

from custom_components.smart_scale.scales.xiaomi_ms3001 import ble_input


def client(battery=None, fails=False):
    chars = {}
    if battery is not None:
        chars[ble_input.BATTERY_LEVEL] = SimpleNamespace(uuid=ble_input.BATTERY_LEVEL, properties=["read"])
    service = SimpleNamespace(uuid="0000fe95-0000-1000-8000-00805f9b34fb",
                              characteristics=[SimpleNamespace(uuid="00000050-0000-1000-8000-00805f9b34fb",
                                                               properties=["read"])])

    async def read(char):
        if fails:
            raise OSError("gone")
        return bytes([battery])
    return SimpleNamespace(services=type("S", (), {"get_characteristic": staticmethod(chars.get),
                                                   "__iter__": lambda self: iter([service])})(),
                           read_gatt_char=read)


class ProbeTest(unittest.IsolatedAsyncioTestCase):
    async def test_battery_when_the_scale_has_the_standard_service(self):
        self.assertEqual(await ble_input.probe(client(battery=87)), 87)

    async def test_nothing_when_it_has_not_or_reading_fails(self):
        self.assertIsNone(await ble_input.probe(client()))
        self.assertIsNone(await ble_input.probe(client(battery=50, fails=True)))


if __name__ == "__main__":
    unittest.main()
