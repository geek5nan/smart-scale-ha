# Record why each Xiaomi session ended

## Decisions

The record lives in the connection sensor's attributes (`last_read_outcome`, `last_read_attempt`, `last_read_wait_s`, `last_read_duration_s`, next to the existing `last_read_at`, `last_read_received` and `last_read_error`), not in a new store. HA's recorder already keeps every state write, ten days by default, so each session can be looked up by time without new storage or a retention policy. The values are counts and durations only, with no reading or person, so they are as safe to share as the existing attributes.

`wait_s` counts from the first advertisement of the wake, so a retry's value includes the earlier sessions of that wake; `attempt` tells them apart.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [binary_sensor.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/binary_sensor.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
