# Hold a long supervision timeout on the Xiaomi link

## Why

About six seconds after a connection opens, the MS3001 asks for a 30 ms interval with a 0.9 s supervision timeout, and the proxy accepts it (seen on 2026-11-30 in the proxy's verbose log: `interval=24 latency=0 timeout=90`). A person standing on the scale lowers its signal by about 15 dB, measured 1–2 m away, for the whole weighing. The link then drops with `0x08` before the report.

## What Changes

While a session is connected, the collector applies a 30 ms interval with a 32 s supervision timeout through the proxy's connection-parameter API, and re-applies it every 5 s so the scale's own request does not stick. The ESPHome proxy firmware is unchanged.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Link supervision.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_link_params.py](../../../tests/test_ms3001_link_params.py)
