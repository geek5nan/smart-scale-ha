"""FG2508WB weighings over Home Assistant's Bluetooth.

The scale wakes and advertises (an iBeacon) when someone steps on it; the
collector connects at the next advertisement and holds the connection until it
goes idle. Only one central can hold it at a time. A weighing is:
locked weight (D5) -> write the matched person's profile (FFB1) -> impedance
(D6) about eight seconds later. Without a profile the scale reports zero
impedance; a profile written at the lock was verified to arrive in time.
"""
import asyncio
from dataclasses import dataclass
import logging
from typing import Callable

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import callback
from homeassistant.util import dt

from ...core.bodycomp import Profile
from .protocol import StableWeight, battery, impedance, profile_packet

NOTIFY = "0000ffb2-0000-1000-8000-00805f9b34fb"
WRITE = "0000ffb1-0000-1000-8000-00805f9b34fb"
# An idle connection is renewed after this long without a frame. A connected idle
# scale sends a few stored records and then nothing, while someone standing on it
# streams weights; so every frame restarts the count and a weighing is never cut.
IDLE_S = 300
IMPEDANCE_WAIT_S = 20
COOLDOWN_S = 1   # after a session: reconnect at the next advertisement, the scale is blind meanwhile
RETRY_S = 10     # after a failed connection
OFFLINE_AFTER_S = 300
# Written when nobody can be matched: the scale then shows an obviously wrong
# body fat, which tells the person standing on it that HA did not recognise them.
UNKNOWN = Profile(male=False, age=80, height_cm=140)

_LOG = logging.getLogger(__name__)


@dataclass
class Weighing:
    weight_kg: float
    measured_at: str
    battery: int | None = None
    impedance: list[float] | None = None


class Collector:
    """choose(kg) -> (Profile, context) runs at the lock; on_lock/on_done report progress."""

    def __init__(self, hass, address: str, *, choose: Callable, on_lock: Callable, on_done: Callable,
                 on_status: Callable = lambda: None):
        self.hass, self.address = hass, address
        self.choose, self.on_lock, self.on_done, self.on_status = choose, on_lock, on_done, on_status
        self.last_seen = None
        self.rssi = None
        self.connected = False
        self._task = None
        self._ended_at = None
        self._pause = COOLDOWN_S
        self._stopped = False

    def start(self, entry):
        self.entry = entry
        every = getattr(bluetooth, "async_register_advertisement_callback", None)
        if every is not None:
            entry.async_on_unload(every(self.hass, self._advertised, self.address))
        entry.async_on_unload(bluetooth.async_register_callback(
            self.hass, self._advertised, {"address": self.address, "connectable": True},
            bluetooth.BluetoothScanningMode.PASSIVE,
        ))
        entry.async_on_unload(self.stop)

    @callback
    def stop(self):
        self._stopped = True
        if self._task and not self._task.done():
            self._task.cancel()

    def online(self, now=None) -> bool:
        """Connected, or advertising within the last five minutes."""
        now = now or dt.utcnow()
        return self.connected or (self.last_seen is not None
                                  and (now - self.last_seen).total_seconds() < OFFLINE_AFTER_S)

    @callback
    def _advertised(self, info, change=None):
        was_online = self.online()
        self.last_seen = dt.utcnow()
        self.rssi = getattr(info, "rssi", None)
        if not was_online:
            self.on_status()
        if self._stopped or (self._task and not self._task.done()):
            return
        loop = asyncio.get_running_loop()
        if self._ended_at is not None and loop.time() - self._ended_at < self._pause:
            return
        device = bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
        if device is not None:
            self._task = self.entry.async_create_background_task(self.hass, self._session(device), "FG2508WB")

    async def _session(self, device):
        self._pause = RETRY_S
        try:
            await self.weigh(device)
            self._pause = COOLDOWN_S
        except (BleakError, TimeoutError, OSError) as exc:
            _LOG.debug("FG2508WB session ended: %s: %s", type(exc).__name__, exc)
        except Exception:  # noqa: BLE001 - a background task must not die silently
            _LOG.exception("FG2508WB session failed")
        finally:
            self._ended_at = asyncio.get_running_loop().time()

    async def weigh(self, device, connect=establish_connection):
        """One connection. A locked weight is always handed to on_done, whatever fails after it."""
        ended, locked, measured, active = asyncio.Event(), asyncio.Event(), asyncio.Event(), asyncio.Event()
        decoder = StableWeight()
        state = {"battery": None, "weighing": None, "impedance": None, "context": None}

        def received(_, data):
            data = bytes(data)
            active.set()
            if (level := battery(data)) is not None:
                state["battery"] = level
            if (kg := decoder.feed(data)) is not None and state["weighing"] is None:
                state["weighing"] = Weighing(kg, dt.utcnow().isoformat(), state["battery"])
                _LOG.debug("FG2508WB weight locked: %s kg", kg)
                self.on_lock(state["weighing"])
                locked.set()
            elif (result := impedance(data)) is not None and state["weighing"] is not None:
                state["impedance"] = result[1]
                _LOG.debug("FG2508WB impedance: %s", result[1])
                measured.set()

        client = await connect(BleakClient, device, "FG2508WB",
                               disconnected_callback=lambda _: ended.set(), max_attempts=2)
        self.connected = True
        _LOG.debug("FG2508WB connected")
        self.on_status()
        outcome = "idle"
        try:
            await client.start_notify(NOTIFY, received)
            while (first := await _first((locked, ended, active), IDLE_S)) is active:
                active.clear()
            if first is locked:
                await client.write_gatt_char(WRITE, self._profile(state), response=False)
                _LOG.debug("FG2508WB profile written")
                await _first((measured, ended), IMPEDANCE_WAIT_S)
            outcome = "scale disconnected" if ended.is_set() else "done" if first is locked else "idle"
        finally:
            _LOG.debug("FG2508WB session over (%s)", outcome)
            self.connected = False
            self.last_seen = dt.utcnow()
            try:
                await client.disconnect()
            except (BleakError, TimeoutError, OSError):
                pass
            self.on_status()
            if (weighing := state["weighing"]) is not None:
                weighing.impedance = state["impedance"] or None
                await self.on_done(weighing, state["context"])
        return state["weighing"]

    def _profile(self, state) -> bytes:
        """The matched member's profile, or the unknown one if it cannot be encoded."""
        profile, state["context"] = self.choose(state["weighing"].weight_kg)
        now = dt.now()
        for candidate in (profile, UNKNOWN):
            try:
                return profile_packet(
                    timestamp=int(now.timestamp()), utc_offset_s=int(now.utcoffset().total_seconds()),
                    height_cm=round(candidate.height_cm), age=candidate.age, male=candidate.male)
            except ValueError:
                _LOG.warning("FG2508WB member profile out of range (age %s, %s cm); sending the unknown profile",
                             candidate.age, candidate.height_cm)
        raise AssertionError("unknown profile must encode")


async def _first(events, timeout: float):
    """The first of the events (in the given priority order) that is set, or None on timeout."""
    tasks = [asyncio.ensure_future(event.wait()) for event in events]
    await asyncio.wait(tasks, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
    for task in tasks:
        task.cancel()
    return next((event for event in events if event.is_set()), None)
