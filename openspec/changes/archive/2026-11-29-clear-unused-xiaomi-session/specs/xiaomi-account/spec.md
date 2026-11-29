## ADDED Requirements

### Requirement: Session removal

Explicitly disabling or removing the last cloud consumer of a Xiaomi session SHALL erase the saved Mi Fitness login.

#### Scenario: Switch to local collection

- **WHEN** a configured user disables the last active sync consumer
- **THEN** the reusable cloud session is removed and the scale's BLE binding remains usable.

#### Scenario: Routine reload

- **WHEN** an entry with sync enabled reloads
- **THEN** its saved cloud session remains available.
