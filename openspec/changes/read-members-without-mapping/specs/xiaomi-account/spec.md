## ADDED Requirements

### Requirement: Member list with a setup sign-in

Reading the Mi Fitness member list SHALL work with a sign-in saved while the scale's Bluetooth binding was fetched, which has no imported member mapping.

#### Scenario: Scale added by signing in

- **WHEN** the scale was added by signing in to fetch its binding and HA starts with Mi Fitness enabled
- **THEN** the member list is read without an error and the household's virtual members can be listed.
