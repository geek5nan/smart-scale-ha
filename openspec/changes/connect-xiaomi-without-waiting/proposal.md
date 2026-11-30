# Connect to the Xiaomi scale without waiting for packets

## Why

A proxy at the edge of the MS3001's range passes on only one of its advertisements every few seconds. Two steps waited for the next packet: the first packet of a wake often arrives before HA has recorded a connectable route, and a retry after a failed session started only on a packet after a 10-second pause. On 2026-11-30, the scale woke at 10:40:44 and HA saw its first packet at 10:40:48.9. The session started 7.8 s later, on the next packet. The link then dropped, and the retry came 18 s after that. By then the weighing was over.

## What Changes

The route is looked up again every 0.25 s for up to 3 s after the packet that starts a session. A session without a report is retried 3 s after it ends, from a timer, if the scale has advertised since. Without a packet since the session ended, the next packet starts the retry, as before.

## Capabilities

### Modified Capabilities

- `scale-xiaomi-ms3001` — Prompt connection.

## Impact

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
