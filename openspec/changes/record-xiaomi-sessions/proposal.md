# Record why each Xiaomi session ended

## Why

Finding out why a weighing was missed took live proxy logs and repeated weighings on 2026-11-30. The connection sensor kept only the end time, the report count and an error, and a session that ended quietly carried no error. A dropped link and a weighing that was over before the link opened looked the same.

## What Changes

Each session records an outcome (`report`, `no_measurement`, `link_lost`, `error`, `connect_failed`), its attempt number in the wake, the seconds from the scale waking to the link opening, and how long the link stayed up. They are attributes of the connection sensor, so HA's history keeps them.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Session record.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [binary_sensor.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/binary_sensor.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py) · [test_ms3001_link_params.py](../../../tests/test_ms3001_link_params.py)
