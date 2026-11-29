# Preserve distinct weighings and reconcile source arrival order

## Decisions

Index strong source identities before considering weight and time. For cross-source matching, prefer full impedance and weight; permit weak weight-only evidence only for a unique one-to-one pairing. A second independent cloud ID must survive even inside the weight-only time window. Retain both native payloads and define aliases for existing IDs so an old manual assignment still resolves. Exercise migration against a synthetic pre-change archive.

## Pairing and stored state

Pairing is computed at ingest and stored, so the projection is the same after any reload. A cloud record that arrives after its Bluetooth twin is kept on the observation (`cloud_id`, `cloud_report`); the Bluetooth key stays the weighing. An observation that arrives after its cloud record points at it (`paired`); the cloud key stays the weighing and the observation key is listed in `Aliases`, so an assignment made on it before this change still resolves. New assignments are stored under the canonical key and clear any alias assignment. `cloud_sync.correlate` runs after every ingest and is idempotent, which also corrects existing archives.

## Observed on a real archive (2026-11-29)

After the change, 9 previously hidden pairs of Mi Fitness records reappeared: all had distinct cloud IDs and none was a missed Bluetooth pairing. Six were weight-only pending items 13–57 s apart, three paired a weight-only record with a full report of the same weight. They look like several uploads from one weighing, but they are separate records in Mi Fitness and stay separate here as this change requires. Folding such same-scale bursts is left to a separate proposal.

## Implementation and verification entry points

[cloud_sync.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/cloud_sync.py) · [ble_history.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_history.py) · [test_ms3001_cloud_sync.py](../../../tests/test_ms3001_cloud_sync.py)
