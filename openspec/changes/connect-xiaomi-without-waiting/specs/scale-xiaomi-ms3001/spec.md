## ADDED Requirements

### Requirement: Prompt connection

The collector SHALL NOT depend on further advertisements to start a session that is already due, when the proxy passes on few of them.

#### Scenario: Route recorded after the first packet

- **WHEN** the packet that starts a session arrives before HA has a connectable route to the scale
- **THEN** the collector looks for the route again within a fraction of a second, without waiting for another packet.

#### Scenario: Retry with sparse packets

- **WHEN** a session ends without a report and the scale has advertised since
- **THEN** the collector starts the retry when the pause ends, without waiting for another packet.

#### Scenario: Scale went quiet

- **WHEN** a session ends without a report and no packet has arrived since
- **THEN** the collector does not connect until the scale advertises again.
