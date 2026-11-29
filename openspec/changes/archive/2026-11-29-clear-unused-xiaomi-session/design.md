# Clear the unused Xiaomi session

## Decisions

The sync integration signals explicit disable or removal. The Xiaomi account layer owns credential disposal. Preserve Bluetooth bindings and retain the login on ordinary reload. If a future adapter shares the session, erase it when its last cloud consumer is disabled.

## Implementation and verification entry points

[session.py](../../../custom_components/smart_scale/vendors/xiaomi/session.py) · [flow.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/flow.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
