# Xiaomi eight-electrode scale (MS3001, XMTZC01YM)

## Purpose

Use the device binding supplied by [Xiaomi account services](../xiaomi-account/spec.md) to authenticate this model. Decode its electrode and identity fields and calculate composition for an assigned report.

## Requirements

### Requirement: Report capture

The collector SHALL authenticate the FE95 session and preserve the stable weight and complete report when supplied by the scale.

#### Scenario: Report follows a lock

- **WHEN** a full report arrives for the current weight lock
- **THEN** the archive stores the raw report and decoded values, including the reported low- and high-frequency electrode paths.

#### Scenario: Weight alone

- **WHEN** the scale locks a positive weight but supplies no composition report
- **THEN** the weight remains available without invented impedance values.

### Requirement: MS3001 identity decoding

The adapter SHALL decode the owner UID and virtual member ID from an attributed MS3001 composition report and pass them to the Xiaomi account member resolver.

#### Scenario: Scale owner identified

- **WHEN** a composition report with body measurements carries a valid owner UID and virtual ID zero
- **THEN** the adapter identifies the account holder under that UID.

#### Scenario: Incomplete measurement

- **WHEN** only a Bluetooth weight lock is present
- **THEN** the lock alone does not establish the person's identity.

### Requirement: MS3001 V432 calculation

The integration SHALL support local V432 calculation for a manually assigned MS3001 report with twelve valid impedances and an eligible profile.

#### Scenario: Unsupported input

- **WHEN** impedance is incomplete or the model rejects the profile
- **THEN** the report retains weight and BMI where height is available.

#### Scenario: Reference calculation

- **WHEN** the local calculator accepts a supported input vector
- **THEN** its 57 outputs match the expected reference for that vector.

### Requirement: Correlation of Bluetooth and cloud observations

The MS3001 adapter SHALL preserve distinct cloud records and expose each uniquely correlated cross-source weighing exactly once.

#### Scenario: Different IDs at equal weight

- **WHEN** two distinct cloud record IDs contain equal weight a few minutes apart
- **THEN** both measurements remain visible and individually addressable.

#### Scenario: Reordered sources

- **WHEN** the same report is delivered as cloud then BLE or BLE then cloud, replayed and reloaded
- **THEN** the device and assigned member each see the same single logical weighing with both reports accessible.

#### Scenario: Ambiguous match

- **WHEN** several observations fit a weight-only cross-source candidate
- **THEN** each distinct observation is preserved until identity can be resolved.

## Verification

[test_ble_history_members.py](../../../tests/test_ble_history_members.py) · [test_ble_member_read.py](../../../tests/test_ble_member_read.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py) · [test_v432.py](../../../tests/test_v432.py)
