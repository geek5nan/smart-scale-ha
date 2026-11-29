"""AFU x Welland FG2508WB: weight and foot-to-foot impedance, assigned to household members."""
from datetime import timedelta
import logging

from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt

from ...const import DOMAIN
from ...core import bodycomp, matching, measurements as measurements_mod, people as people_mod, timeline
from .session import UNKNOWN, Collector

_LOG = logging.getLogger(__name__)
LOCK_SIGNAL = DOMAIN + "_afu_lock_{}"
STATUS_SIGNAL = DOMAIN + "_afu_status_{}"
STATUS_REFRESH = timedelta(seconds=30)


class AfuScale:
    """One FG2508WB, a device of the brand entry."""

    def __init__(self, hass, entry, address, people, store):
        from .flow import title
        self.hass, self.entry, self.people, self.store = hass, entry, people, store
        self.address, self.title = address, title(address)
        self.scale_id = f"afu:{self.address}"
        self.collector = Collector(hass, self.address, choose=self.choose, on_lock=self.on_lock,
                                   on_done=self.on_done, on_status=self.on_status)

    @callback
    def on_status(self, *_):
        async_dispatcher_send(self.hass, STATUS_SIGNAL.format(self.address))

    def choose(self, weight_kg):
        # The latest weighing on any scale is the reference, so gradual changes keep matching.
        found = matching.match(weight_kg, timeline.references(self.hass, self.people))
        person = self.people.get(found.person)
        if person is None:
            return UNKNOWN, found
        return people_mod.profile(person, dt.now().date()), found

    def on_lock(self, weighing):
        async_dispatcher_send(self.hass, LOCK_SIGNAL.format(self.address), weighing)

    async def on_done(self, weighing, found):
        found = found or matching.Match(None, "no_lock")
        record = {
            "scale": self.scale_id,
            "measured_at": weighing.measured_at,
            "weight_kg": weighing.weight_kg,
            "battery": weighing.battery,
            "impedance": weighing.impedance,
            "person": found.person,
            "match": {"reason": found.reason, "distance_kg": found.distance_kg},
            "profile_written": "person" if found.person else "unknown",
        }
        record["quality"] = self.quality(record, found.person)
        await self.store.async_add(record)
        _LOG.info("FG2508WB weighing %.1f kg, person=%s (%s), impedance=%s %s", weighing.weight_kg,
                  found.person, found.reason, weighing.impedance, record["quality"])
        async_dispatcher_send(self.hass, measurements_mod.SIGNAL)

    def quality(self, record, person_id):
        if not record.get("impedance"):
            return "missing"
        low, high = record["impedance"][:2]
        recent = self.store.recent_lows(person_id, record["scale"]) if person_id else []
        return bodycomp.impedance_quality(low, high, recent)


async def async_setup_entry(hass, entry):
    from homeassistant.setup import async_setup_component
    if not await async_setup_component(hass, "bluetooth", {}):
        raise ConfigEntryNotReady("Waiting for Home Assistant Bluetooth")
    people = await people_mod.async_get(hass)
    store = await measurements_mod.async_get(hass)
    scales = entry.runtime_data = {
        address: AfuScale(hass, entry, address, people, store) for address in entry.data.get("addresses", [])}
    for scale in scales.values():
        scale.collector.start(entry)
        entry.async_on_unload(async_track_time_interval(hass, scale.on_status, STATUS_REFRESH))
    # A scale added by discovery or removed with its device changes the addresses: reload.
    entry.async_on_unload(entry.add_update_listener(_reload))


async def _reload(hass, entry):
    hass.config_entries.async_schedule_reload(entry.entry_id)


def _remove_device(hass, entry, keys):
    """Deleting a scale's device removes the scale; the update listener reloads the entry."""
    addresses = entry.data.get("addresses", [])
    hass.config_entries.async_update_entry(entry, data={**entry.data, "addresses": [a for a in addresses if a not in keys]})
    return True


async def _add_sensors(hass, entry, async_add_entities):
    from .sensor import add_entities
    await add_entities(hass, entry, async_add_entities)


def _add_binary_sensors(hass, entry, async_add_entities):
    from .binary_sensor import add_entities
    add_entities(hass, entry, async_add_entities)


def _brand():
    from ...brand import Brand
    from ...const import MODEL_AFU
    from .flow import AfuFlow
    return Brand(model=MODEL_AFU, setup=async_setup_entry, flow=AfuFlow, add_step="afu_search",
                 remove_device=_remove_device, platforms={"sensor": _add_sensors, "binary_sensor": _add_binary_sensors},
                 panel_removal=lambda entry, keys: "device" if keys.intersection(entry.data.get("addresses", [])) else None,
                 sources=("afu",))


BRAND = _brand()
