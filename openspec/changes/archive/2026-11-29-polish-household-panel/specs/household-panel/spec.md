## ADDED Requirements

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

Switching tabs in the settings dialog SHALL NOT change the dialog's size or position, and tab labels SHALL stay on one line.

#### Scenario: Switching between devices and data sources

- **WHEN** an administrator switches from Devices to Data sources and back
- **THEN** the dialog's frame does not move.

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
