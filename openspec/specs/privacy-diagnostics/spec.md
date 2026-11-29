# Privacy and diagnostics

## Purpose

Protect device bindings and account credentials when exporting integration diagnostics.

## Requirements

### Requirement: Credential redaction

Config entry diagnostics SHALL redact the Bluetooth binding and device identifiers from entry settings.

#### Scenario: Download a Xiaomi diagnostic

- **WHEN** the entry holds a Bluetooth key, device ID and address
- **THEN** the diagnostic data omits their values.

### Requirement: Default diagnostic contents

Default diagnostics SHALL omit precise measurement times and individual body measurements for every household member.

#### Scenario: Export from one scale

- **WHEN** the household has records from two scales
- **THEN** the export contains useful aggregate status without either scale's individual weights or timestamps.

## Verification

[test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
