# Preserve explicit pending ownership

## Decisions

Represent automatic, explicit member and explicit pending separately. Interpret old missing overrides as automatic; manual pending changes local history only.

## Implementation and verification entry points

[measurements.py](../../../custom_components/smart_scale/core/measurements.py) · [household.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/household.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
