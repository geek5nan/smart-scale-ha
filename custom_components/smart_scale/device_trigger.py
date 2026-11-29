"""Device trigger "Weighed" on each household member: an automation can start when someone weighs."""
import voluptuous as vol
from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, EVENT_WEIGHING

TRIGGER_TYPES = {"weighed"}
TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend({vol.Required(CONF_TYPE): vol.In(TRIGGER_TYPES)})


def _is_member(hass, device_id) -> bool:
    device = dr.async_get(hass).async_get(device_id)
    return bool(device) and any(domain == DOMAIN and key.startswith("member_") for domain, key in device.identifiers)


async def async_get_triggers(hass, device_id):
    if not _is_member(hass, device_id):
        return []
    return [{CONF_PLATFORM: "device", CONF_DOMAIN: DOMAIN, CONF_DEVICE_ID: device_id, CONF_TYPE: "weighed"}]


async def async_attach_trigger(hass, config, action, trigger_info):
    event_config = event_trigger.TRIGGER_SCHEMA({
        event_trigger.CONF_PLATFORM: "event",
        event_trigger.CONF_EVENT_TYPE: EVENT_WEIGHING,
        event_trigger.CONF_EVENT_DATA: {"device_id": config[CONF_DEVICE_ID]},
    })
    return await event_trigger.async_attach_trigger(hass, event_config, action, trigger_info, platform_type="device")
