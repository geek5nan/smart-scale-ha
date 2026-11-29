## ADDED Requirements

### Requirement: Paged household and member history

A user SHALL be able to reach every archived weighing through paged history and member filtering.

#### Scenario: Sparse member

- **WHEN** a member's most recent weighing is older than the newest 500 household rows
- **THEN** their record appears when that member is selected and can be opened.

#### Scenario: Page boundary

- **WHEN** several weighings share a timestamp at the end of a page
- **THEN** continuing the same query returns every remaining record once.
