"""MS3001 entities: the latest weighing, and when its Bluetooth was last seen.

Weighings themselves are read in the sidebar panel; the household members'
sensors carry each person's figures.
"""
from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory, UnitOfMass
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .instance import suffix
from .config import settings
from .history import DOMAIN
from .model import PENDING

STATUS_SIGNAL = "smart_scale_ms3001_status"


def add_entities(entry, async_add_entities, device=None):
    entities = [LatestWeight(device, suffix(entry))]
    if settings(entry).get("ble_enabled"):
        entities += [LastSeen(device, suffix(entry)), Signal(device, suffix(entry))]
    async_add_entities(entities)


def bluetooth_status(hass, scope="") -> dict:
    """{"last_seen": datetime, "rssi": int} of the scale's latest advertisement, kept by ble_input."""
    return hass.data.get(DOMAIN + scope, {}).get("bluetooth_status", {})


class _Status(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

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
        self._attr_native_value = bluetooth_status(self.hass, self.scope).get(self.field)
        self.async_write_ha_state()


class LastSeen(_Status, RestoreSensor):
    """The scale only advertises while someone is on it, so this is the last time it was heard.
    It stays put while the phone app holds the connection; a restart keeps the last value."""
    _attr_translation_key = "last_seen"
    _attr_unique_id = "ms3001_last_seen"
    entity_id = "sensor.ms3001_last_seen"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    field = "last_seen"

    async def async_added_to_hass(self):
        if not bluetooth_status(self.hass, self.scope) and (last := await self.async_get_last_sensor_data()):
            self.hass.data.get(DOMAIN + self.scope, {}).setdefault("bluetooth_status", {})["last_seen"] = last.native_value
        await super().async_added_to_hass()


class Signal(_Status):
    _attr_unique_id = "ms3001_rssi"
    entity_id = "sensor.ms3001_signal_strength"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_registry_enabled_default = False
    field = "rssi"


class LatestWeight(SensorEntity):
    """The newest MS3001 weighing, like the FG2508WB's weight entity."""
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "weight"
    _attr_unique_id = "ms3001_weight"
    entity_id = "sensor.ms3001_weight"  # stable, whatever the device is called
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_native_unit_of_measurement = UnitOfMass.KILOGRAMS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, device=None, scope=""):
        self.scope = scope
        self._attr_unique_id = self._attr_unique_id + scope
        self.entity_id = self.entity_id + scope
        self._attr_device_info = device

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, DOMAIN + self.scope, self.refresh))
        self.refresh()

    @callback
    def refresh(self):
        from .household import metrics, rows
        items = rows(self.hass, self.scope)
        if not items:
            return
        key, record = max(items, key=lambda item: int(item[0]))
        row = record["row"]
        values = metrics(row, record.get("detail", {}))
        pending = row.get("person") in (None, PENDING)
        self._attr_native_value = row["weight"]
        self._attr_extra_state_attributes = {
            "measured_at": row["time"],
            "measurement_id": "ms3001" + self.scope + ":" + key,
            "person": None if pending else row.get("name"),
            "body_fat": None if pending else values.get("body_fat"),
            "heart_rate": values.get("heart_rate"),
        }
        if self.hass is not None:
            self.async_write_ha_state()
