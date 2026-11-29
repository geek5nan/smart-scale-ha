"""Xiaomi settings from the configuration entry."""

from .ble_protocol.credentials import parse_credentials


def device_id(data):
    return str(data.get("device_id") or "")


def load_binding(hass, data):
    device = device_id(data)
    if "binding" not in data:
        raise ValueError("no binding")
    return parse_credentials(data["binding"], device)


def register_binding_action(hass, entry):
    import voluptuous as vol
    from homeassistant.core import SupportsResponse
    from ...core.entry_actions import register
    from ...errors import error

    async def read(call):
        try:
            uid, key, _, mac = load_binding(hass, entry.data)
        except ValueError:
            return {"configured": False}
        result = {"configured": True}
        if call.data["reveal"]:
            user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
            if not user or not user.is_admin:
                raise error("admin_required")
            result["binding"] = {"device_id": device_id(entry.data), "uid": uid, "mac": mac, "key": key.hex()}
        return result

    name = "read_bluetooth_binding"
    register(hass, entry, name, read, admin=True, schema=vol.Schema({
        vol.Optional("reveal", default=False): bool,
    }), supports_response=SupportsResponse.ONLY)
