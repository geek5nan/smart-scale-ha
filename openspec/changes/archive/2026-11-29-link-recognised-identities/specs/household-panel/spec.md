## ADDED Requirements

### Requirement: Weighing states and identity linking

The panel SHALL distinguish a member's weighing, an unconfirmed weighing, and a weighing whose scale identity no member is linked to. For the last, choosing a member SHALL open that member's profile with the identity selected, so saving links the identity rather than assigning one weighing. Recognised but unlinked identities SHALL be listed for administrators with the other weighings that need action.

#### Scenario: Recognised weighing in the picker

- **WHEN** an administrator opens the owner picker for a weighing the scale recognised but no member is linked to
- **THEN** no option is ticked, and choosing a member opens their profile with that identity selected.

#### Scenario: Unlinked identity in the action area

- **WHEN** the household has members and a scale identity with weighings is linked to none of them
- **THEN** the identity is listed with its latest weighing and a choice of members, the closest by weight suggested.

#### Scenario: New member

- **WHEN** an administrator adds a member
- **THEN** sex starts unselected and must be chosen.

### Requirement: Readable history

History SHALL label its columns, keep a weighing's status visible when the owner name is shortened, and open a weighing's details from anywhere on its row except its own buttons.

#### Scenario: Phone width

- **WHEN** history is shown 390 px wide for a recognised but unlinked weighing
- **THEN** the "not linked" badge stays visible and body fat carries its label.
