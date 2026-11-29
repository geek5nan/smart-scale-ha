# Preserve distinct weighings and reconcile source arrival order

## Why

Two distinct weight-only cloud records can collapse into one row. A cloud record followed by its BLE twin can remain visible twice.

## What Changes

- Preserve source record identity and correlate unique observations in either arrival order.
- Retain the canonical history ID, report details and ownership across reload and replay.

## Capabilities

### Modified Capabilities

- `household-history` — Canonical measurement identity.
- `scale-xiaomi-ms3001` — Correlation of Bluetooth and cloud observations.

## Impact

MS3001 cloud import, Bluetooth archive projection, member timeline, and stored overrides.
