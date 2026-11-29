# Clarify household weight matching

## Decisions

The shared matcher owns distance and tolerance policy. The FG2508WB adapter consumes its result when choosing a profile to send at lock. Preserve the existing one-kilogram gap rule.

## Implementation and verification entry points

[matching.py](../../../custom_components/smart_scale/core/matching.py) · [__init__.py](../../../custom_components/smart_scale/scales/afu_fg2508wb/__init__.py) · [test_core.py](../../../tests/test_core.py)
