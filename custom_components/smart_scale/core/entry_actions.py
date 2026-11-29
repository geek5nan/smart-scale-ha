"""Route a shared HA action to the selected configuration entry."""
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from ..const import DOMAIN


def routes(hass):
    return hass.data.setdefault("smart_scale_entry_actions", {})


def available(hass, name, entry_id=None):
    if entry_id is None:
        return hass.services.has_service(DOMAIN, name)
    return entry_id in routes(hass).get(name, {})


def register(hass, entry, name, handler, *, schema=None, supports_response, admin=False):
    handlers = routes(hass).setdefault(name, {})
    if not handlers:
        async def dispatch(call):
            target = call.data.get("entry_id")
            if target is None and len(handlers) == 1:
                target = next(iter(handlers))
            if target not in handlers:
                raise ServiceValidationError("Select the scale's config entry (entry_id)")
            return await handlers[target](call)

        schema = (schema or vol.Schema({})).extend({vol.Optional("entry_id"): str})
        if admin:
            async_register_admin_service(hass, DOMAIN, name, dispatch, schema, supports_response=supports_response)
        else:
            hass.services.async_register(DOMAIN, name, dispatch, schema, supports_response=supports_response)
    handlers[entry.entry_id] = handler

    def remove():
        if handlers.get(entry.entry_id) is handler:
            del handlers[entry.entry_id]
        if not handlers:
            hass.services.async_remove(DOMAIN, name)
            routes(hass).pop(name, None)
    entry.async_on_unload(remove)
