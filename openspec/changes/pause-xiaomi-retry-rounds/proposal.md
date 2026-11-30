# Pause between Xiaomi retry rounds instead of giving up

## Why

The MS3001 can keep advertising for minutes after a missed weighing, its Bluetooth icon blinking. The collector counted all of that as one wake. After three sessions without a report it stopped connecting until the scale had been silent for 15 seconds. On 2026-11-30, the three sessions at 11:04 dropped before a report. The scale kept advertising until at least 11:08:53, and the next weighing during that time started no session.

## What Changes

After a round of three sessions without a report, the collector pauses 60 seconds and then starts another round while the scale keeps advertising.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Retry rounds.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
