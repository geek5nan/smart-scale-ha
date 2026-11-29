## ADDED Requirements

### Requirement: Settings action scope

Settings SHALL label the direction of each data transfer, expose the affected scale for account actions, and distinguish local member import from remote member management.

#### Scenario: Inspecting a source

- **WHEN** an administrator opens source settings
- **THEN** the transfer direction and saved status are visible; a change takes effect only after explicit submission.

#### Scenario: Managing members

- **WHEN** an administrator opens member settings
- **THEN** local creation, cloud import or linking, and remote directory edits have distinct actions.

#### Scenario: Checking scale status

- **WHEN** a scale connection, last-seen timestamp or battery reading changes in HA
- **THEN** Overview and Devices show consistent live status. Administrators can open Devices from Overview; missing telemetry does not imply a device failure.

## MODIFIED Requirements

### Requirement: Household panel settings

Administrators SHALL be able to manage devices, data sources, accounts and household members on an administrator-only Settings page. Switching tabs SHALL preserve a source draft for the selected scale. Opening a tab SHALL NOT submit settings or start a cloud login.

#### Scenario: Inspecting data sources

- **WHEN** an administrator opens Devices or Platforms and accounts
- **THEN** saved choices are shown as editable controls and no configuration flow starts.
- **WHEN** the administrator saves edits
- **THEN** the panel submits the selected scale's choices through its configuration flow; canceling unsaved edits restores saved choices.

#### Scenario: Local-only household

- **WHEN** an administrator opens settings without a Xiaomi scale
- **THEN** device and member management remain available, and Platforms and accounts explains that no cloud account is available.

### Requirement: Stable settings dialog

Settings SHALL use a desktop section directory or a mobile drill-down within the panel. Opening a member editor or a confirmation SHALL retain the surrounding settings context.

#### Scenario: Opening cloud controls from a device

- **WHEN** an administrator follows the Mi Fitness sync link for the second of two scales
- **THEN** the account section opens with that scale selected. Its cloud import and upload choices are scoped to that entry; Bluetooth reception remains a per-device setting.

#### Scenario: Mobile navigation

- **WHEN** an administrator opens Settings on a phone
- **THEN** the section index offers Devices, Platforms and accounts, and Household members. Returning from a section brings focus back to its index entry.

#### Scenario: Switching between devices and data sources

- **WHEN** a desktop administrator moves between Devices and the cloud controls under Platforms and accounts
- **THEN** the section navigation stays in place.

#### Scenario: Adding household members

- **WHEN** an administrator wants to add a member
- **THEN** the action is available under Settings → Household members. An empty household also offers first-member onboarding on Overview. The panel header has no add-member action.
