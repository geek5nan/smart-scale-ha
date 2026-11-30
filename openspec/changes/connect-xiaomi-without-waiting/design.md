# Connect to the Xiaomi scale without waiting for packets

## Decisions

One timer per scale, cancelled on unload and replaced whenever a new step is scheduled.

After the packet that starts a session, a missing route is looked up again every `ROUTE_POLL_S` (0.25 s) until `ROUTE_WAIT_S` (3 s) has passed. Then the attempt is handed back to the packet path (`Wake.postpone`), so a route that never appears costs no attempt.

A session without a report schedules a retry `RETRY_S` (3 s, down from 10 s) after it ends. `Wake.due` lets it start only if the scale has advertised since that session ended, so a scale that went to sleep is not connected to blindly. Without such a packet the retry waits for the next one, as before, and the per-wake limit of three sessions still applies.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
