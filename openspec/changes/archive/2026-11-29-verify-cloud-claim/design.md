# Verify the same cloud record before claim cleanup

## Decisions

Compare the identifier when the endpoints expose the same ID namespace. Treat conflicting device or member metadata as a failed verification even when time and weight match. For responses without a shared identifier, document and test which fields independently establish unique identity. If equivalence cannot be established, keep the pending item. Exercise the workflow using fake endpoints with counters for each mutation.

## Observed identity fields

A read-only comparison of the two endpoints (2026-11-29) found that member history rows carry no device or serial fields, but every member row at a device report's creation time had the same record `id` as that report. Device reports carry `id`, `deviceId`, `sn` and `accountId`. Cleanup therefore requires: the device report for this `did`, serial, account and weight; exactly one member row at that time; that row's `id` equal to the report's; and equal weight, impedances and heart rate where both carry them.

## Implementation and verification entry points

[claims.py](../../../custom_components/smart_scale/scales/xiaomi_ms3001/claims.py) · [test_ms3001_claims.py](../../../tests/test_ms3001_claims.py)
