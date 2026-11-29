# Mi Fitness reconciliation

## Purpose

Optionally synchronize device reports, pending records and member assignments with Mi Fitness.

## Requirements

### Requirement: Optional cloud access

The integration SHALL support Bluetooth collection without enabling Mi Fitness sync and SHALL offer sync and optional upload as separate choices.

#### Scenario: Local configuration

- **WHEN** cloud sync is disabled and a valid Bluetooth binding exists
- **THEN** local collection is available without starting a scheduled Mi Fitness fetch.

### Requirement: Import and retry

Sync SHALL read recent device records and the outstanding claim queue and retain confirmed cloud data in the archive.

#### Scenario: New cloud measurement

- **WHEN** a returned device record has no corresponding local observation
- **THEN** the archive gains a cloud record with its native report.

### Requirement: Claim journal

The claim workflow SHALL journal submitted mutations and use readback on retry after an uncertain write.

#### Scenario: Unknown submission result

- **WHEN** an earlier claim upload timed out and the target record cannot yet be read back
- **THEN** retry leaves the queue item and does not submit the upload again.

#### Scenario: Cleanup removes the verified record

- **WHEN** queue cleanup also removes the verified member record and both absences are reconfirmed
- **THEN** the workflow can restore the saved payload once and verify the restored report.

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

### Requirement: Optional member directory for onboarding

An administrator SHALL be able to read the account holder and virtual members for the selected scale once while configuring Bluetooth-only operation, without retaining a cloud session. With cloud sync enabled, opening the directory SHALL read the current list. The directory SHALL supply available profile hints only for explicitly creating a member and SHALL be excluded from diagnostics.

#### Scenario: Initialize or link a member

- **WHEN** the administrator selects a directory entry
- **THEN** they can confirm a new local member or explicitly link an existing one without replacing its profile. Display names and weights alone never establish links.

## Verification

[test_ms3001_cloud_sync.py](../../../tests/test_ms3001_cloud_sync.py) · [test_ms3001_claims.py](../../../tests/test_ms3001_claims.py) · [test_ms3001_reconcile.py](../../../tests/test_ms3001_reconcile.py) · [test_xiaomi_login.py](../../../tests/test_xiaomi_login.py)
