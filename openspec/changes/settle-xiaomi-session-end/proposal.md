# Settle how a Xiaomi session ends

## Why

After a Bluetooth proxy restarts, the first connection to the MS3001 takes 30–40 s, so the weighing is often over before the session authenticates. The session then waits in `ready`, times out, logs a warning and counts as a failure, although nothing went wrong. A link that drops before any report ends without an error and is not retried. Reloading the entry during a session raised a `KeyError` from the status update.

## What Changes

A session that authenticated and saw no new measurement ends without a warning. Any session without a report is retried while the scale stays awake, within the existing per-wake limit. The status update is skipped once the entry has unloaded.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Session end.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
