# Preserve explicit pending ownership

## Why

Clearing a manual assignment currently lets the scale immediately reclaim the record.

## What Changes

Represent automatic, explicit member and explicit pending separately.

## Capabilities

### Modified Capabilities

- `household-history` — Explicit pending assignment.

## Impact

[measurements.py](../../../custom_components/smart_scale/core/measurements.py) · [household.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/household.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
