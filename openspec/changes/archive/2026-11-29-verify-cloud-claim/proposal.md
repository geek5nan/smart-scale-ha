# Verify the same cloud record before claim cleanup

## Why

A member-history row from another scale can currently satisfy readback when time and weight coincide. That proof is used to authorize deletion of the pending record.

## What Changes

- Verify device and member views identify the same cloud record before cleanup.
- Preserve pending data and the retry journal on ambiguous or conflicting readback.

## Capabilities

### Modified Capabilities

- `xiaomi-mi-fitness` — Proof before pending cleanup.

## Impact

Mi Fitness claim readback, cleanup, restoration and upload verification.
