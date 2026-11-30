# Pause between Xiaomi retry rounds instead of giving up

## Decisions

`Wake.ended` resets the attempt count when a round of `MAX_ATTEMPTS` (3) sessions without a report ends, and sets the next start `ROUND_PAUSE_S` (60 s) later. The retry timer is scheduled for that time. A round costs the proxy at most three connections, so a scale that advertises for minutes is not hammered, and someone stepping on it within a minute of a failed round is still caught by the next round. A silence longer than `WAKE_GAP_S` still starts a fresh wake at once.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
