## ADDED Requirements

### Requirement: Canonical measurement identity

The household timeline SHALL retain one stable addressable measurement for observations uniquely correlated by a source. Distinct measurements SHALL remain individually addressable.

#### Scenario: Source enriches a weighing

- **WHEN** an adapter attaches another observation to an assigned weighing and the archive reloads
- **THEN** both the device and the member timeline show the same single weighing with its original assignment and resolvable measurement ID.
