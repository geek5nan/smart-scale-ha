# AFU × Welland A1 (FG2508WB)

## Purpose

Discover and configure this model, supply a member profile, and interpret its weight and foot-to-foot impedance.

## Requirements

### Requirement: Discovery and lock

The collector SHALL recognise the supported name or model-specific beacon and use stable live weight frames for new measurements.

#### Scenario: Stored record at connection

- **WHEN** a stored frame precedes an unstable weight and a stable lock
- **THEN** only the stable live weight starts the new weighing.

### Requirement: Profile and impedance

The collector SHALL supply a profile after the weight locks and keep the locked weight when usable impedance is unavailable.

#### Scenario: Matched member

- **WHEN** the chosen member has an encodable profile and the scale returns a valid impedance pair
- **THEN** the weighing contains the locked weight and returned impedance.

#### Scenario: Interrupted session

- **WHEN** a profile write fails after a stable lock
- **THEN** the collector still delivers the locked weight for recording.

### Requirement: Multiple FG2508WB scales

HA SHALL group configured AFU FG2508WB addresses under one AFU entry.

#### Scenario: Second AFU scale

- **WHEN** a second distinct AFU is added
- **THEN** both addresses belong to the existing brand entry.

#### Scenario: Existing scale

- **WHEN** the same configured AFU advertises again
- **THEN** the integration retains one configured address for it.

### Requirement: AFU estimates

AFU composition SHALL use member profile and usable foot-to-foot impedance for adult estimates.

#### Scenario: Missing impedance or underage member

- **WHEN** an assigned AFU record lacks usable impedance or its member was under 18 at measurement
- **THEN** the calculated metrics retain weight and BMI and omit body-fat estimates.

### Requirement: Member selection at lock

The FG2508WB collector SHALL use household weight references to select the profile written at weight lock.

#### Scenario: Missing reference

- **WHEN** no member has a usable reference
- **THEN** the weighing awaits confirmation.

## Verification

[test_afu_discovery_matcher.py](../../../tests/test_afu_discovery_matcher.py) · [test_afu_protocol.py](../../../tests/test_afu_protocol.py) · [test_afu_session.py](../../../tests/test_afu_session.py) · [test_core.py](../../../tests/test_core.py) · [HA setup](../../../tests/test_smart_scale_integration.py)
