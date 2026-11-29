"""Xiaomi settings from the configuration entry."""

from .ble_protocol.credentials import parse_credentials


def device_id(data):
    return str(data.get("device_id") or "")


def load_binding(hass, data):
    device = device_id(data)
    if "binding" not in data:
        raise ValueError("no binding")
    return parse_credentials(data["binding"], device)
