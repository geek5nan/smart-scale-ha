## ADDED Requirements

### Requirement: Shared household initialization

Adding either supported brand SHALL initialize exactly one household entry with its member actions and, when the HA frontend is loaded, the sidebar panel.

#### Scenario: First scale

- **WHEN** a fresh installation configures only the Xiaomi scale or only an AFU scale
- **THEN** the user can add a member and open the panel.

#### Scenario: Concurrent setup

- **WHEN** both brand entries initialize together
- **THEN** a single household owns the actions and member devices.
