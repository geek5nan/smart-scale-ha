## ADDED Requirements

### Requirement: Session start on wake

The collector SHALL start a Bluetooth session for each wake of the bound scale, including a wake whose advertisement is identical to the previous one.

#### Scenario: Repeat weighing

- **WHEN** the scale advertises again after a silence, minutes after the previous session, with the same advertisement
- **THEN** the collector starts a new session.

#### Scenario: Still awake after a session

- **WHEN** the scale keeps advertising after a session that ended normally
- **THEN** the collector does not start another session until the scale has been silent.

#### Scenario: Failed connection

- **WHEN** a session ends without a report because the connection failed and the scale keeps advertising
- **THEN** the collector retries after a pause, a bounded number of times per wake.

#### Scenario: Connection status

- **WHEN** a session is still establishing its connection
- **THEN** the Bluetooth connection status reads disconnected until the connection opens.
