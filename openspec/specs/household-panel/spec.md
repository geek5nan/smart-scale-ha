# Household panel

## Purpose

Manage scales, data sources and household members from the Home Assistant sidebar.

## Requirements

### Requirement: Household panel settings

Administrators SHALL be able to open one settings dialog from the household panel with tabs for devices, data sources and household members. Switching tabs SHALL preserve unsaved source choices. Opening settings or changing tabs SHALL NOT submit settings or start a cloud login.

#### Scenario: Local-only household

- **WHEN** an administrator opens settings without a Xiaomi scale
- **THEN** the device and member tabs remain available and the data tab explains that there are no adjustable sources.

### Requirement: Continue a one-time member import

After a successful one-time directory read, the active data tab SHALL open the available member picker. The administrator SHALL explicitly select the person to add or link.

#### Scenario: Reload delays the directory action

- **WHEN** settings are saved and the action takes time to become available
- **THEN** the panel retries discovery for a bounded interval and offers a way to reopen the picker without repeating the import.

#### Scenario: Administrator closes settings during reload

- **WHEN** the administrator closes settings before the refreshed directory action is available
- **THEN** the panel does not open a directory dialog afterward.

### Requirement: Accessible dialogs and member fields

Dialogs SHALL expose their visible title as their accessible name. Member profile and identity controls SHALL expose localized labels to assistive technology.

#### Scenario: Navigating the member form

- **WHEN** a user opens the member form with the keyboard
- **THEN** the dialog and the name, birth year, height, reference weight and provider selectors can be identified by name.

### Requirement: Panel text in every language

Every panel surface SHALL render in each shipped language. Catalog entries SHALL be literal text or `{0}` templates, never a value computed when the catalog was written.

#### Scenario: Adding a member in English

- **WHEN** an English-speaking administrator opens the member form
- **THEN** the form renders with localized month names and can be saved.

#### Scenario: Catalog check

- **WHEN** the panel catalogs are validated
- **THEN** no value contains traces of a computed leftover such as "Invalid Date", "NaN" or "undefined".

### Requirement: Readable weighing rows

A weighing row SHALL show its weight and its details action at every supported width. A shortened owner name SHALL remain available in full.

#### Scenario: Phone width

- **WHEN** the history is shown 390 px wide and the owner name is long
- **THEN** the name is shortened while the weight and the details action stay visible.

#### Scenario: Desktop width

- **WHEN** the history is shown 1280 px wide
- **THEN** the owner name uses the free space before the readings instead of being cut beside empty columns.

### Requirement: Stable settings dialog

Switching tabs in the settings dialog SHALL NOT move the dialog's top edge or its tabs; only its height follows the content. Tab labels SHALL stay on one line.

#### Scenario: Switching between devices and data sources

- **WHEN** an administrator switches from Devices to Data sources and back
- **THEN** the dialog's top edge and tabs stay where they were.

### Requirement: Explained data sources

Each data source option in the panel SHALL state what it does under its label, in the user's language.

#### Scenario: Reading members once

- **WHEN** an administrator looks at the option to read Mi Fitness members once
- **THEN** the option explains that it imports the member list once without keeping sync on.

### Requirement: Reachable dialog close

Weighing details SHALL offer a labelled close control in the dialog header, and the report summary SHALL NOT show separators without content on both sides.

#### Scenario: Long report

- **WHEN** a user opens a full eight-electrode report
- **THEN** the close control is visible without scrolling.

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
