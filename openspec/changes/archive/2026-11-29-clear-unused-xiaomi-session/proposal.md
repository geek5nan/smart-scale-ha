# Clear the unused Xiaomi session

## Why

Disabling sync currently retains a reusable login despite the documented retention promise.

## What Changes

The sync integration signals explicit disable or removal.

## Capabilities

### Modified Capabilities

- `xiaomi-account` — Session removal.

## Impact

[session.py](../../../custom_components/smart_scale/vendors/xiaomi/session.py) · [flow.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/flow.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
