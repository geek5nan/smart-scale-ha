# Settle how a Xiaomi session ends

## Decisions

The wake decision now keys on whether a session delivered a report, not on whether it raised. A report ends the wake's sessions; anything else (a failed connection, a dropped link, or an authenticated wait that timed out) is retried 10 seconds later while the scale keeps advertising, still at most three sessions per wake. A scale that stays awake after a missed weighing is then still connected when someone steps on it again.

Only an exception outside the authenticated wait is logged as a warning and recorded as the last session's error.

The status update reads the entry's data with `get` and returns when it is gone, because unloading removes that data before the cancelled session's cleanup runs.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
