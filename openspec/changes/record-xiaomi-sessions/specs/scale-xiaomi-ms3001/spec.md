## ADDED Requirements

### Requirement: Session record

Each Bluetooth session SHALL leave a record on the connection sensor of why it ended and how long it took, without any reading or household member.

#### Scenario: Weighing missed

- **WHEN** a session ends without a report
- **THEN** the connection sensor shows whether the connection failed, the link was lost, an error ended it, or the scale had no new measurement, with the attempt number, the seconds from wake to connection and the connection's duration.

#### Scenario: Weighing recorded

- **WHEN** a session delivers a report
- **THEN** its record shows the outcome `report` with the same timings.
