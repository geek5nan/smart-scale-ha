# Hold a long supervision timeout on the Xiaomi link

## Decisions

The collector uses `set_connection_params` on HA's Bleak client. For an ESPHome proxy, it maps to the API's `BluetoothSetConnectionParamsRequest`, which proxies with the `CONNECTION_PARAMS_SETTING` feature support. On other adapters, HA's wrapper uses its own path or logs that the backend lacks support. This needs no change to the proxy firmware.

The interval stays at the 30 ms the scale asks for; only the supervision timeout changes, to 32 s, the BLE maximum. Within it the link layer keeps retransmitting, so a report sent while the antenna is shadowed arrives once the person steps off.

HA does not learn when the scale changes the parameters, so a task re-applies them every 5 s while connected. The first time the proxy refuses, it stops for that session. It is cancelled when the session ends.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_link_params.py](../../../tests/test_ms3001_link_params.py)
