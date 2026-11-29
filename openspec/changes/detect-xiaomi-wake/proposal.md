# Detect each Xiaomi scale wake

## Why

The MS3001 repeats the same FE95 advertisement at every wake. HA's change-driven Bluetooth callback skips an unchanged advertisement until its five-minute availability check has dropped the device, so a weighing within minutes of the last one started no session. The connection status also read Connected while a connection was still being attempted.

## What Changes

Watch every advertisement of the bound scale and start a session when it advertises again after a silence. Retry a failed session a few times while the scale stays awake. Report Connected only once the connection is open.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Session start on wake.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
