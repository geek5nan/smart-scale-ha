"""Whether Home Assistant is reading the MS3001 over Bluetooth right now, and how the last read went."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .instance import suffix
from .config import settings
from .sensor import STATUS_SIGNAL, bluetooth_status


def add_entities(entry, async_add_entities, device=None):
    if settings(entry).get("ble_enabled"):
        async_add_entities([Connected(device, suffix(entry))])


class Connected(BinarySensorEntity):
    """On while HA holds a session; the scale is asleep (and this off) most of the time."""
    _attr_has_entity_name = True
    _attr_translation_key = "bluetooth_connected"
    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_unique_id = "ms3001_connected"
    entity_id = "binary_sensor.ms3001_connected"

    def __init__(self, device=None, scope=""):
        self.scope = scope
        self._attr_unique_id = self._attr_unique_id + scope
        self.entity_id = self.entity_id + scope
        self._attr_device_info = device

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, STATUS_SIGNAL + self.scope, self.refresh))
        self.refresh()

    @callback
    def refresh(self):
        status = bluetooth_status(self.hass, self.scope)
        self._attr_is_on = bool(status.get("connected"))
        last = status.get("last_session") or {}
        self._attr_extra_state_attributes = {
            "last_read_at": last.get("at"), "last_read_received": last.get("received"),
            "last_read_error": last.get("error"), "last_read_outcome": last.get("outcome"),
            "last_read_attempt": last.get("attempt"), "last_read_wait_s": last.get("wait_s"),
            "last_read_duration_s": last.get("duration_s"), "battery": status.get("battery")}
        self.async_write_ha_state()
