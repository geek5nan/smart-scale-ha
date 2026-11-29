## ADDED Requirements

### Requirement: Focused member import

Starting a Mi Fitness member import from the panel SHALL open a step that explains what is read and that a Xiaomi sign-in may follow, with one action to start, and a way back to the other data source settings. Sync settings SHALL stay as they were.

#### Scenario: Import from the empty state

- **WHEN** an administrator chooses to add or link members from Mi Fitness
- **THEN** the panel shows the import step instead of the data source checklist.

### Requirement: No sideways scroll in forms

Panel dialogs SHALL NOT scroll horizontally at 390 px wide; long inline actions wrap.

#### Scenario: Member form on a phone

- **WHEN** the member form offers to use the latest reading as reference weight at 390 px
- **THEN** the action wraps within the dialog.
