"""Collect authenticated reports using the Bluetooth adapters managed by HA."""
import asyncio
import logging

from bleak import BleakClient
from bleak_retry_connector import establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import SupportsResponse, callback
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt

from .ble_protocol.session import Reader
from .ble_members import MemberQuery
from .history import DOMAIN as HISTORY
from .sensor import STATUS_SIGNAL

_LOG = logging.getLogger(__name__)


def uuid(short):
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


class SessionError(Exception):
    """A diagnostic safe to include in the HA log."""


BATTERY_LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"  # the standard GATT Battery Level, if the scale has one
_inventory_logged = False


async def probe(client):
    """Read-only: which GATT services the scale offers, and its battery level if it exposes the standard one."""
    global _inventory_logged
    if not _inventory_logged:
        _inventory_logged = True
        services = {str(s.uuid): sorted(f"{c.uuid}({','.join(c.properties)})" for c in s.characteristics)
                    for s in client.services}
        _LOG.info("MS3001 GATT services: %s", services)
    char = client.services.get_characteristic(BATTERY_LEVEL)
    if char is None or "read" not in char.properties:
        return None
    try:
        value = await client.read_gatt_char(char)
    except Exception:  # noqa: BLE001 - optional; never let it end the session
        return None
    return value[0] if value else None


async def collect(device, binding, ingest, members, on_battery=None):
    queue = asyncio.Queue(maxsize=256)
    overflow = False

    def enqueue(item):
        nonlocal overflow
        if queue.full():
            overflow = True
        else:
            queue.put_nowait(item)

    client = await establish_connection(BleakClient, device, "MS3001", max_attempts=2,
                                        disconnected_callback=lambda _: enqueue(None))
    stage = "discover FE95"
    try:
        if on_battery is not None and (level := await probe(client)) is not None:
            on_battery(level)
        service = client.services.get_service(uuid("fe95"))
        chars = {ch: service.get_characteristic(uuid(ch)) for ch in ("0050", "0051", "0052")} if service else {}
        if not chars or not all(chars.values()):
            raise SessionError("FE95 or required characteristics missing")
        stage = "read FE95/0050"
        version = await client.read_gatt_char(chars["0050"])
        if version != bytes((0, 3, 15)):
            raise SessionError("unexpected FE95/0050 version")

        for ch in ("0051", "0052"):
            stage = f"subscribe FE95/{ch}"
            await client.start_notify(chars[ch], lambda _, data, channel=ch: enqueue((channel, bytes(data))))

        writes, events = [], []
        wake = object()
        members.wake = lambda: enqueue(wake)
        reader = Reader(binding, lambda ch, buf: writes.append((ch, buf)), emit=lambda *args: None,
                        on_lock=lambda *args: events.append(("lock", *args)),
                        on_member=members.member,
                        on_report=lambda *args: events.append(("report", *args)))
        reader.mtu = max(20, min(512, chars["0052"].max_write_without_response_size))
        stage = "verify owner"
        reader.begin()
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 30
        while not overflow:
            members.send_if_requested(reader)
            for ch, buf in writes:
                if client.is_connected:
                    stage = f"write FE95/{ch} during {reader.step}"
                    await client.write_gatt_char(chars[ch], buf, response=False)
            writes.clear()
            stage = f"wait during {reader.step}"
            item = await asyncio.wait_for(queue.get(), 180 if reader.step == "ready" else deadline - loop.time())
            if item is None:
                return
            if item is wake:
                continue
            stage = f"receive FE95/{item[0]} during {reader.step}"
            reader.receive(*item)
            for event in events:
                stage = "archive report"
                await ingest(ble=event)
            events.clear()
        raise BufferError("Notification queue full")
    except SessionError:
        raise
    except Exception as exc:
        # Exception messages from third-party code can contain packet or account data.
        safe_reasons = {"device signature mismatch", "bad challenge format",
                        "scale did not confirm", "owner status not confirmed"}
        reason = str(exc) if isinstance(exc, ValueError) and str(exc) in safe_reasons else type(exc).__name__
        raise SessionError(f"{stage}: {reason}") from None
    finally:
        members.detach()
        await client.disconnect()


def setup(hass, entry, binding, ingest):
    mac = bytes.fromhex(binding[3].replace(":", "").replace("-", ""))[::-1]
    task = None
    members = MemberQuery(binding[0])
    domain, service = entry.domain, "read_scale_members"
    async_register_admin_service(hass, domain, service, members.read, supports_response=SupportsResponse.ONLY)
    entry.async_on_unload(lambda: hass.services.async_remove(domain, service))

    def update_status(**fields):
        hass.data[HISTORY].setdefault("bluetooth_status", {}).update(fields)
        async_dispatcher_send(hass, STATUS_SIGNAL)

    async def run(device):
        received = 0

        async def counted(**event):
            nonlocal received
            received += 1
            await ingest(**event)

        update_status(connected=True)
        outcome = None
        try:
            await collect(device, binding, counted, members, on_battery=lambda level: update_status(battery=level))
        except SessionError as exc:
            # Waiting in "ready" until the scale sleeps is how a normal session ends.
            outcome = None if received and "during ready" in str(exc) else str(exc)
            if outcome:
                _LOG.warning("MS3001 Bluetooth session ended: %s", exc)
        except Exception as exc:
            outcome = type(exc).__name__
            _LOG.warning("MS3001 Bluetooth session ended (%s)", outcome)
        finally:
            update_status(connected=False, last_session={
                "at": dt.utcnow().isoformat(), "received": received, "error": outcome})

    @callback
    def discovered(info, change):
        nonlocal task
        if info.service_data.get(uuid("fe95"), b"")[5:11] != mac:
            return
        update_status(last_seen=dt.utcnow(), rssi=info.rssi)
        if task and not task.done():
            return
        device = bluetooth.async_ble_device_from_address(hass, info.address, connectable=True)
        if device is not None:
            task = entry.async_create_background_task(hass, run(device), "MS3001 Bluetooth")

    entry.async_on_unload(bluetooth.async_register_callback(
        hass, discovered, {"service_data_uuid": uuid("fe95"), "connectable": True},
        bluetooth.BluetoothScanningMode.PASSIVE))
