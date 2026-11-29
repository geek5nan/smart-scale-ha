# Suppress events for restored history

## Decisions

Distinguish initial source restoration from live insertion, new cloud import and actual reassignment. Preserve the existing event name, payload and device trigger.

## Implementation and verification entry points

[__init__.py](../../../custom_components/smart_scale/household/__init__.py) · [timeline.py](../../../custom_components/smart_scale/core/timeline.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
