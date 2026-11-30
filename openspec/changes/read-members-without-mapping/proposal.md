# Read Mi Fitness members with a sign-in saved during setup

## Why

When a Xiaomi scale is added by signing in to fetch its Bluetooth binding, the saved Mi Fitness sign-in has no `members` field (the imported member mapping). Reading the member list then raised `KeyError: 'members'`. The log showed `Reading the Mi Fitness member list failed (KeyError)` at every start, and `list_virtual_members` failed with a server error.

## What Changes

A missing mapping reads as empty, and a sign-in saved at the end of setup gets an empty mapping.

## Capabilities

### Modified Capabilities

- `xiaomi-account` — Member list with a setup sign-in.

## Impact

[reconcile.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/reconcile.py) · [flow.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/flow.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
