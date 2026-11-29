## ADDED Requirements

### Requirement: Proof before pending cleanup

A claim SHALL remove a pending item only after both cloud views positively identify the same weighing for the selected scale and member.

#### Scenario: Conflicting rows

- **WHEN** device and member rows have equal times and weights but conflicting shared IDs or device identifiers
- **THEN** the claim remains unverified and sends zero cleanup requests.

#### Scenario: Insufficient evidence

- **WHEN** the member endpoint omits the information needed to establish unique identity
- **THEN** the pending item remains available for a later readback.

#### Scenario: Verified replay

- **WHEN** both views uniquely identify the intended report and an interrupted claim is retried
- **THEN** at most one confirmed member record remains and a previously completed cleanup is not repeated.
