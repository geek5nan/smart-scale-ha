# Suppress events for restored history

## Why

Late registration of an archive source can fire an automation for an old weighing.

## What Changes

Distinguish initial source restoration from live insertion, new cloud import and actual reassignment.

## Capabilities

### Modified Capabilities

- `household-history` — Restored history is silent.

## Impact

[__init__.py](../../../custom_components/smart_scale/household/__init__.py) · [timeline.py](../../../custom_components/smart_scale/core/timeline.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
