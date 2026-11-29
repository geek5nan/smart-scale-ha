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
