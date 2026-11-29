"""The Xiaomi entry's settings: account (Mi Fitness, uploads) and the MS3001's own
(device id, Bluetooth binding, direct read)."""
CLOUD_ENABLED = "cloud_enabled"
BLE_ENABLED = "ble_enabled"  # read the scale directly through HA's Bluetooth
# Upload weighings HA read over Bluetooth to Mi Fitness; only those measured after UPLOAD_SINCE (ms).
UPLOAD = "upload_to_mi_fitness"
UPLOAD_SINCE = "upload_since"
# hass.data key: the Mi Fitness account in use and the outcome of the last sync, for the panel.
CLOUD_STATUS = "smart_scale_ms3001_cloud"


def settings(entry) -> dict:
    return dict(entry.data)
