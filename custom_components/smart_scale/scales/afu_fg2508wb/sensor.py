"""Entities for an FG2508WB and for the household members it weighs."""
from homeassistant.components.sensor import (
    RestoreSensor, SensorDeviceClass, SensorEntity, SensorStateClass,
)
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory, UnitOfMass
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ...const import DOMAIN, MODEL_FG2508WB
from ...core import measurements as measurements_mod
from . import LOCK_SIGNAL, STATUS_SIGNAL

def scale_device(scale):
    # "AFU scale 11:C7": the last bytes of the address tell several scales apart.
    return DeviceInfo(identifiers={(DOMAIN, scale.address)}, translation_key="afu",
                      translation_placeholders={"suffix": scale.address[-5:]},
                      manufacturer="Welland", model=MODEL_FG2508WB)


async def add_entities(hass, entry, async_add_entities):
    for scale in entry.runtime_data.values():
        async_add_entities([AfuWeight(scale), AfuBattery(scale), AfuSignal(scale)])


class _Latest:
    """Follows the newest stored weighing of this scale."""

    def latest(self):
        records = [r for r in self.hass.data[DOMAIN]["measurements"].records if r["scale"] == self.scale_id]
        return records[-1] if records else None


class AfuWeight(_Latest, RestoreSensor):
    _attr_has_entity_name = True
    _attr_translation_key = "weight"
    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_native_unit_of_measurement = UnitOfMass.KILOGRAMS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, scale):
        self.address = scale.address
        self.scale_id = scale.scale_id
        self._attr_unique_id = f"afu_{self.address}_weight"
        self._attr_device_info = scale_device(scale)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if previous := await self.async_get_last_sensor_data():
            self._attr_native_value = previous.native_value
        if previous_state := await self.async_get_last_state():
            if measured_at := previous_state.attributes.get("measured_at"):
                self._attr_extra_state_attributes = {"measured_at": measured_at}
        self.async_on_remove(async_dispatcher_connect(self.hass, LOCK_SIGNAL.format(self.address), self.locked))
        self.async_on_remove(async_dispatcher_connect(self.hass, measurements_mod.SIGNAL, self.refresh))
        self.refresh()

    @callback
    def locked(self, weighing):
        self._attr_native_value = weighing.weight_kg
        self._attr_extra_state_attributes = {"measured_at": weighing.measured_at, "status": "measuring"}
        self.async_write_ha_state()

    @callback
    def refresh(self):
        if (record := self.latest()) is None:
            return
        person = self.hass.data[DOMAIN]["people"].get(record.get("person"))
        self._attr_native_value = record["weight_kg"]
        self._attr_extra_state_attributes = {
            "measured_at": record["measured_at"],
            "measurement_id": record["id"],
            "person": person["name"] if person else None,
            "match": record["match"]["reason"],
            "impedance_ohm": record.get("impedance"),
            "impedance_quality": record["quality"],
        }
        if self.hass is not None:
            self.async_write_ha_state()


class AfuBattery(_Latest, RestoreSensor):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, scale):
        self.scale_id = scale.scale_id
        self._attr_unique_id = f"afu_{scale.address}_battery"
        self._attr_device_info = scale_device(scale)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if previous := await self.async_get_last_sensor_data():
            self._attr_native_value = previous.native_value
        self.async_on_remove(async_dispatcher_connect(self.hass, measurements_mod.SIGNAL, self.refresh))
        self.refresh()

    @callback
    def refresh(self):
        record = self.latest()
        if record and record.get("battery") is not None:
            self._attr_native_value = record["battery"]
            self.async_write_ha_state()


class AfuSignal(SensorEntity):
    """Strength of the latest advertisement, refreshed with the online status."""
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_registry_enabled_default = False

    def __init__(self, scale):
        self.scale = scale
        self.address = scale.address
        self._attr_unique_id = f"afu_{self.address}_rssi"
        self._attr_device_info = scale_device(scale)

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, STATUS_SIGNAL.format(self.address), self.refresh))
        self.refresh()

    @callback
    def refresh(self):
        self._attr_native_value = self.scale.collector.rssi
        self.async_write_ha_state()
