## ADDED Requirements

### Requirement: Explicit pending assignment

A household user's explicit pending decision SHALL override automatic attribution for the same weighing.

#### Scenario: Remove a linked owner

- **WHEN** a user sends an automatically owned Xiaomi weighing back to Pending
- **THEN** it appears once in Pending and is absent from the member's timeline after reloading or receiving the same report again.

#### Scenario: Select another member

- **WHEN** the user assigns that pending record to a member
- **THEN** the same device record appears once under the selected member.
