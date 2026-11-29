# Household and weighing history

## Purpose

Unify scale records in a member timeline and expose attribution and automation actions.

## Requirements

### Requirement: Household members

Administrators SHALL be able to create and edit member profiles while retaining a stable household member ID.

#### Scenario: Member renamed

- **WHEN** an administrator updates an existing member's name
- **THEN** weighings assigned to that ID remain associated with the member.

### Requirement: Weight references

The household SHALL supply weight-based matchers with each member's most recent assigned weight across supported scales, falling back to the entered reference when no assigned weight exists.

#### Scenario: No usable reference

- **WHEN** no household member has either kind of reference
- **THEN** the household provides no matching reference.

### Requirement: Personal timeline

The household SHALL expose device measurements in chronological order and support filtering by household member.

#### Scenario: Member query

- **WHEN** a caller lists measurements for one household member
- **THEN** the response contains measurements belonging to that member, with measurement IDs usable for details.

### Requirement: Member automation

The integration SHALL expose a Weighed device trigger for household members and include the member, measurement identity, source and weight in the corresponding event.

#### Scenario: New individual weighing

- **WHEN** a new weighing receives a member assignment while the household is active
- **THEN** automations can observe smart_scale_weighing with that member's device ID.

### Requirement: Restored history is silent

Restoring persisted weighings SHALL produce zero Weighed events regardless of source load order.

#### Scenario: Late source registration

- **WHEN** an archive containing assigned records becomes available after the household loads and then sends its first update
- **THEN** previously persisted assignments cause no automation events; a newly attributed measurement still triggers once.

### Requirement: Canonical measurement identity

The household timeline SHALL retain one stable addressable measurement for observations uniquely correlated by a source. Distinct measurements SHALL remain individually addressable.

#### Scenario: Source enriches a weighing

- **WHEN** an adapter attaches another observation to an assigned weighing and the archive reloads
- **THEN** both the device and the member timeline show the same single weighing with its original assignment and resolvable measurement ID.

### Requirement: Platform identity links

A household member SHALL retain its local member ID and MAY link one opaque identity per platform. Each platform identity SHALL belong to at most one household member. Linking SHALL preserve the local profile, history and other platform links. Existing MS3001 links SHALL resolve under Mi Fitness.

#### Scenario: Matching identifiers on two platforms

- **WHEN** two platforms both return the same identifier string
- **THEN** each link is scoped to its platform and either can be added independently.

#### Scenario: Repeat or conflicting link

- **WHEN** an administrator repeats the same link or selects an identity already linked elsewhere
- **THEN** a repeat succeeds without further changes and a conflict preserves both members.

## Verification

[test_core.py](../../../tests/test_core.py) · [test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py) · [test_ms3001_history.py](../../../tests/test_ms3001_history.py)
