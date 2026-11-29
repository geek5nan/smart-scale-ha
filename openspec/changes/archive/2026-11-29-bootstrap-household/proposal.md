# Initialize the shared household

## Why

A fresh Xiaomi-only configuration lacks household actions and the panel.

## What Changes

Perform idempotent household initialization for either brand.

## Capabilities

### Modified Capabilities

- `ha-onboarding` — Shared household initialization.

## Impact

[__init__.py](../../../custom_components/smart_scale/__init__.py) · [people.py](../../../custom_components/smart_scale/core/people.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
