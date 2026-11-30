"""Collect authenticated reports using the Bluetooth adapters managed by HA."""
import asyncio
import logging

from bleak import BleakClient
from bleak_retry_connector import establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import SupportsResponse, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt

from ...core.entry_actions import register
from .instance import suffix
from .ble_protocol.session import Reader
from .ble_members import MemberQuery
from .history import DOMAIN as HISTORY
from .sensor import STATUS_SIGNAL

_LOG = logging.getLogger(__name__)


def uuid(short):
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


class SessionError(Exception):
    """A diagnostic safe to include in the HA log."""


WAKE_GAP_S = 15       # awake, the scale advertises about twice a second; a longer silence means it slept
RETRY_S = 3           # a session without a report is retried while the scale keeps advertising
ROUTE_POLL_S = 0.25   # how often to look for HA's connectable route after the first packet of a wake
ROUTE_WAIT_S = 3      # how long to look before waiting for the next packet instead
MAX_ATTEMPTS = 3      # sessions in a round of retries
ROUND_PAUSE_S = 60    # the pause after a round without a report while the scale keeps advertising
STATUS_EVERY_S = 30   # last-seen and signal updates while the scale keeps advertising


class Wake:
    """Decides which advertisement starts a session.

    HA's change-driven callback stays silent when the scale wakes with the same
    advertisement it had before it slept, until HA's five-minute availability check
    has dropped it. So every packet is watched here, and a silence longer than
    WAKE_GAP_S marks a new wake.

    A weak proxy may pass on only one packet every few seconds, so a retry also
    starts from a timer once the scale has advertised since the session ended.

    The scale can keep advertising for minutes after a missed weighing, so a
    round of MAX_ATTEMPTS sessions without a report is followed by a pause, not
    by giving up until it sleeps.
    """

    def __init__(self):
        self.last = None       # the last advertisement, or the end of the last session
        self.heard = None      # the last advertisement
        self.woke = None       # the first advertisement of this wake
        self.ended_at = None
        self.attempts = 0
        self.retry_at = None   # None while a session runs or after one succeeded

    def seen(self, now):
        """An advertisement while a session runs."""
        self.last = self.heard = now

    def advert(self, now) -> bool:
        """True when this advertisement should start a session."""
        if self.last is None or now - self.last > WAKE_GAP_S:
            self.attempts, self.retry_at, self.woke = 0, now, now
        self.last = self.heard = now
        if self.retry_at is None or now < self.retry_at or self.attempts >= MAX_ATTEMPTS:
            return False
        self.attempts += 1
        self.retry_at = None
        return True

    def postpone(self, now):
        """No connectable route yet (the very first packet reaches us before HA records it); not an attempt."""
        self.attempts -= 1
        self.retry_at = now + 1

    def ended(self, now, failed):
        self.last = self.ended_at = now
        if not failed:
            self.retry_at = None
        elif self.attempts >= MAX_ATTEMPTS:
            self.attempts, self.retry_at = 0, now + ROUND_PAUSE_S
        else:
            self.retry_at = now + RETRY_S

    def due(self, now) -> bool:
        """True when the retry time has come and the scale has advertised since the session ended."""
        if (self.retry_at is None or now < self.retry_at or self.attempts >= MAX_ATTEMPTS
                or self.heard is None or self.heard <= self.ended_at):
            return False
        self.attempts += 1
        self.retry_at = None
        return True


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


# Connection parameters held for the whole session (interval in 1.25 ms, timeout in 10 ms). About
# six seconds after connecting the scale asks for a 30 ms interval with a 0.9 s supervision timeout,
# and the proxy accepts. A person standing on the scale shadows its antenna for longer than that,
# so the link was lost mid-weighing. Keep the interval it asks for with the longest timeout BLE
# allows; the link layer retries until the person steps off and the report then still arrives.
LINK_PARAMS = (24, 24, 0, 3200)
LINK_PARAMS_EVERY_S = 5


async def hold_link_params(client, every=LINK_PARAMS_EVERY_S):
    """Re-apply LINK_PARAMS while connected, through the proxy's connection-parameter API."""
    apply = getattr(client, "set_connection_params", None)
    if apply is None:
        return
    while client.is_connected:
        try:
            await apply(*LINK_PARAMS)
        except Exception as exc:  # noqa: BLE001 - best effort; never end the session over it
            _LOG.debug("MS3001 connection parameters not applied (%s)", type(exc).__name__)
            return
        await asyncio.sleep(every)


async def collect(device, binding, ingest, members, on_battery=None, on_connected=None):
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
    if on_connected is not None:
        on_connected()
    holder = asyncio.get_running_loop().create_task(hold_link_params(client))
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
        holder.cancel()
        members.detach()
        await client.disconnect()


def session_outcome(received, connected, error, quiet):
    """Why a session ended, for the connection sensor's history."""
    if received:
        return "report"
    if not connected:
        return "connect_failed"
    if error:
        return "error"
    return "no_measurement" if quiet else "link_lost"


def setup(hass, entry, binding, ingest):
    raw_mac = bytes.fromhex(binding[3].replace(":", "").replace("-", ""))
    mac = raw_mac[::-1]
    address = ":".join(f"{b:02X}" for b in raw_mac)
    task = None
    timer = None   # a pending route lookup or retry
    wake = Wake()
    status_at = None
    members = MemberQuery(binding[0])
    scope = suffix(entry)
    register(hass, entry, "read_scale_members", members.read, admin=True, supports_response=SupportsResponse.ONLY)

    def update_status(**fields):
        data = hass.data.get(HISTORY + scope)
        if data is None:   # the entry is unloading and took its status with it
            return
        data.setdefault("bluetooth_status", {}).update(fields)
        async_dispatcher_send(hass, STATUS_SIGNAL + scope)

    async def run(device):
        received = 0
        connected_at = None
        quiet = False   # ended in the authenticated wait: no new measurement

        def connected():
            nonlocal connected_at
            connected_at = hass.loop.time()
            update_status(connected=True)

        async def counted(**event):
            nonlocal received
            received += 1
            await ingest(**event)

        outcome = None
        try:
            await collect(device, binding, counted, members, on_battery=lambda level: update_status(battery=level),
                          on_connected=connected)
        except SessionError as exc:
            text = str(exc)
            # Waiting in "ready" until the timeout is how a session ends while the scale stays awake,
            # also when the weighing was over before the connection opened.
            quiet = text.startswith("wait during ready") or (received and "during ready" in text)
            if not quiet:
                outcome = text
                _LOG.warning("MS3001 Bluetooth session ended: %s", exc)
        except Exception as exc:
            outcome = type(exc).__name__
            _LOG.warning("MS3001 Bluetooth session ended (%s)", outcome)
        finally:
            # Without a report, connect again while the scale stays awake: someone may step on it
            # again, or the link dropped before the report.
            now = hass.loop.time()
            attempt = wake.attempts   # before ended() starts a new round
            wake.ended(now, failed=not received)
            # Kept on the connection sensor, so HA's history answers "why was this weighing missed".
            update_status(connected=False, last_session={
                "at": dt.utcnow().isoformat(), "received": received, "error": outcome,
                "outcome": session_outcome(received, connected_at is not None, outcome, quiet),
                "attempt": attempt,
                "wait_s": round(connected_at - wake.woke, 1) if connected_at is not None and wake.woke is not None else None,
                "duration_s": round(now - connected_at, 1) if connected_at is not None else None})
            if not received and HISTORY + scope in hass.data:   # not while the entry unloads
                schedule(wake.retry_at - hass.loop.time(), retry, device.address)

    def schedule(delay, action, *args):
        nonlocal timer
        cancel_timer()
        timer = hass.loop.call_later(delay, action, *args)

    def cancel_timer():
        nonlocal timer
        if timer is not None:
            timer.cancel()
            timer = None

    def connect(address, deadline):
        """Start a session once HA has a connectable route to the scale."""
        nonlocal task, timer
        timer = None
        device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
        if device is not None:
            task = entry.async_create_background_task(hass, run(device), "MS3001 Bluetooth")
        elif hass.loop.time() < deadline:
            # The first packet of a wake can reach us before HA records the route; the next
            # packet may be seconds away on a weak proxy, so look again shortly.
            schedule(ROUTE_POLL_S, connect, address, deadline)
        else:
            wake.postpone(hass.loop.time())

    def retry(address):
        nonlocal timer
        timer = None
        if not (task and not task.done()) and wake.due(hass.loop.time()):
            connect(address, hass.loop.time() + ROUTE_WAIT_S)

    @callback
    def advertised(info, change=None):
        nonlocal status_at
        if info.service_data.get(uuid("fe95"), b"")[5:11] != mac:
            return
        now = hass.loop.time()
        if task and not task.done():
            wake.seen(now)
            return
        start = wake.advert(now)
        if start or status_at is None or now - status_at >= STATUS_EVERY_S:
            status_at = now
            update_status(last_seen=dt.utcnow(), rssi=info.rssi)
        if not start:
            return
        cancel_timer()
        connect(info.address, now + ROUTE_WAIT_S)

    entry.async_on_unload(cancel_timer)
    # Every packet, for wakes that repeat the advertisement the scale had before it slept.
    entry.async_on_unload(bluetooth.async_register_advertisement_callback(hass, advertised, address))
    # Changes only, for an advertised address that differs from the binding's MAC.
    entry.async_on_unload(bluetooth.async_register_callback(
        hass, advertised, {"service_data_uuid": uuid("fe95"), "connectable": True},
        bluetooth.BluetoothScanningMode.PASSIVE))
