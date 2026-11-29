# Clarify household weight matching

## Why

The AFU guide and shared nearest-weight matcher describe different ambiguity thresholds.

## What Changes

The shared matcher owns distance and tolerance policy.

## Capabilities

### Modified Capabilities

- `household-history` — Weight matching ambiguity.

## Impact

[matching.py](../../../custom_components/smart_scale/core/matching.py) · [__init__.py](../../../custom_components/smart_scale/scales/afu_fg2508wb/__init__.py) · [test_core.py](../../../tests/test_core.py)
