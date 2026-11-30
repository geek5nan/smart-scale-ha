## ADDED Requirements

### Requirement: Retry rounds

While the bound scale keeps advertising, the collector SHALL NOT stop connecting for good after a bounded number of sessions without a report.

#### Scenario: Scale stays awake after a failed round

- **WHEN** three sessions in a row end without a report and the scale keeps advertising
- **THEN** the collector pauses about a minute and then starts another round of sessions.

#### Scenario: Within a round

- **WHEN** a session ends without a report and fewer than three sessions have run in the round
- **THEN** the collector retries after a few seconds.
