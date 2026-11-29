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

- **WHEN** setup selects the same physical device ID again
- **THEN** setup leaves the existing entry in place. A different device ID can be added and has its own archive, entities, cloud session and service routing.

### Requirement: Shared household initialization

Adding either supported brand SHALL initialize exactly one household entry with its member actions and, when the HA frontend is loaded, the sidebar panel.

#### Scenario: First scale

- **WHEN** a fresh installation configures only the Xiaomi scale or only an AFU scale
- **THEN** the user can add a member and open the panel.

#### Scenario: Concurrent setup

- **WHEN** both brand entries initialize together
- **THEN** a single household owns the actions and member devices.

## Verification

[test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
