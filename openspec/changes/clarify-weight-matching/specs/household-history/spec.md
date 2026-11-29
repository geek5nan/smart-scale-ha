## ADDED Requirements

### Requirement: Weight matching ambiguity

The household weight matcher SHALL leave a weighing pending if the nearest reference exceeds its tolerance or the runner-up's distance is less than 1 kg farther than the nearest distance.

#### Scenario: Near tie

- **WHEN** the nearest eligible member is less than 1 kg closer than the runner-up
- **THEN** the weighing is pending.

#### Scenario: Decisive match

- **WHEN** the nearest member is within tolerance and the runner-up is at least 1 kg farther away
- **THEN** the nearer member is selected even when both are within tolerance.
