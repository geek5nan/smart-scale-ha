## ADDED Requirements

### Requirement: Restored history is silent

Restoring persisted weighings SHALL produce zero Weighed events regardless of source load order.

#### Scenario: Late source registration

- **WHEN** an archive containing assigned records becomes available after the household loads and then sends its first update
- **THEN** previously persisted assignments cause no automation events; a newly attributed measurement still triggers once.
