## ADDED Requirements

### Requirement: Session end

A Bluetooth session that authenticated but received no new measurement SHALL end without an error. A session that ends without a report SHALL be retried while the scale stays awake, within the per-wake limit.

#### Scenario: Weighing finished before the connection opened

- **WHEN** a session authenticates and no measurement arrives before its wait ends
- **THEN** the session ends without a warning, its last-session status carries no error, and the collector connects again after a pause while the scale keeps advertising.

#### Scenario: Link dropped before a report

- **WHEN** the connection closes before any report
- **THEN** the collector connects again after a pause while the scale keeps advertising.

#### Scenario: Reload during a session

- **WHEN** the entry unloads while a session is open
- **THEN** the session ends without an error in the log.
