## ADDED Requirements

### Requirement: Link supervision

While a Bluetooth session with the scale is connected, the collector SHALL keep the link's supervision timeout long enough to outlast a weighing in which the person on the scale shadows its antenna.

#### Scenario: Scale shortens the timeout

- **WHEN** the scale requests a supervision timeout below a second after the connection opens
- **THEN** the collector restores a 32 s timeout within seconds, keeping the interval the scale asked for.

#### Scenario: Proxy without the parameter API

- **WHEN** the Bluetooth adapter cannot change connection parameters
- **THEN** the session continues with the parameters the link has.
