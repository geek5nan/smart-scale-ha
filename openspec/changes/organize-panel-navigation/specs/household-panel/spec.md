## ADDED Requirements

### Requirement: Household task navigation

The panel SHALL open on Overview with household members first and the latest result accessible in History. History and To review SHALL have their own keyboard-accessible tabs. The queue SHALL distinguish an individual assignment from an identity link and limit the initial number of rows.

#### Scenario: Large review queue

- **WHEN** 52 pending weighings and one unlinked identity are present
- **THEN** Overview shows members; the latest weighing opens from the top of unfiltered History. To review shows the identity group, its affected count, and a bounded list of individual assignments.

#### Scenario: Empty household

- **WHEN** there are no measurements or members
- **THEN** Overview offers administrators the first-member action and both other tabs explain their empty state.

#### Scenario: Members and scale status

- **WHEN** a household has a recent result and items to review
- **THEN** Overview displays members alongside a compact scale-status list on desktop, stacking status after members on phones. The review count is on the To review tab.

#### Scenario: Dismiss an unlinked scale identity

- **WHEN** an administrator dismisses an unlinked Mi Fitness identity
- **THEN** its review group and count disappear across reloads, including subsequent weighings with the same account and member identifier. Its history and cloud profile remain intact. The administrator can restore the reminder from To review.
