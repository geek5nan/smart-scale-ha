# Scale onboarding

## Purpose

Connect supported scales through Home Assistant Bluetooth.

## Requirements

### Requirement: Connectable adapters

The integration SHALL use a connectable HA Bluetooth adapter for GATT sessions, including an active ESPHome proxy.

#### Scenario: Available proxy

- **WHEN** a supported scale advertises in range of a configured connectable proxy
- **THEN** HA can initiate its collection session through that proxy.

### Requirement: Existing Xiaomi configuration

HA SHALL prevent duplicate setup of the current Xiaomi config entry.

#### Scenario: Repeat setup

- **WHEN** MS3001 setup is started with the Xiaomi entry already configured
- **THEN** setup leaves the existing entry in place. The current release supports one configured Xiaomi scale.

### Requirement: Shared household initialization

Adding either supported brand SHALL initialize exactly one household entry with its member actions and, when the HA frontend is loaded, the sidebar panel.

#### Scenario: First scale

- **WHEN** a fresh installation configures only the Xiaomi scale or only an AFU scale
- **THEN** the user can add a member and open the panel.

#### Scenario: Concurrent setup

- **WHEN** both brand entries initialize together
- **THEN** a single household owns the actions and member devices.

### Requirement: Household panel settings

Administrators SHALL be able to open one settings dialog from the household panel with tabs for devices, data sources and household members. Switching tabs SHALL preserve unsaved source choices. Opening settings or changing tabs SHALL NOT submit settings or start a cloud login.

#### Scenario: Local-only household

- **WHEN** an administrator opens settings without a Xiaomi scale
- **THEN** the device and member tabs remain available and the data tab explains that there are no adjustable sources.

## Verification

[test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
