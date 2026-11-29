# Detect each Xiaomi scale wake

## Decisions

Register HA's per-advertisement callback for the bound MAC, which fires for unchanged packets too, and keep the change-driven callback for an advertised address that differs from the binding. Both feed one decision.

Awake, the scale advertises about twice a second. A silence longer than 15 seconds marks a new wake; the end of a session restarts that count, so packets after a finished session do not start another one. A failed session that received nothing is retried after 10 seconds while the scale keeps advertising, at most three sessions per wake. A packet that arrives before HA has recorded a connectable route is retried a second later and is not counted.

Last-seen and signal strength update when a session starts and at most every 30 seconds otherwise, so the per-packet callback does not write state twice a second.

## Implementation and verification entry points

[ble_input.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/ble_input.py) · [test_ms3001_wake.py](../../../tests/test_ms3001_wake.py)
