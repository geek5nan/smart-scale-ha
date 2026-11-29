## ADDED Requirements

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
