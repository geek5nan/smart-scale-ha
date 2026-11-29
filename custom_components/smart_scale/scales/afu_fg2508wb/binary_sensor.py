"""Whether the FG2508WB is reachable: connected now, or advertising recently."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import STATUS_SIGNAL
from .sensor import scale_device


def add_entities(hass, entry, async_add_entities):
    for scale in entry.runtime_data.values():
        async_add_entities([AfuOnline(scale)])


class AfuOnline(BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "online"
    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, scale):
        self.scale = scale
        self.address = scale.address
        self._attr_unique_id = f"afu_{self.address}_online"
        self._attr_device_info = scale_device(scale)

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, STATUS_SIGNAL.format(self.address), self.refresh))
        self.refresh()

    @callback
    def refresh(self):
        collector = self.scale.collector
        self._attr_is_on = collector.online()
        self._attr_extra_state_attributes = {"connected": collector.connected}
        self.async_write_ha_state()
