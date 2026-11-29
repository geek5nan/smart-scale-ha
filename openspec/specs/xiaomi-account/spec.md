# Xiaomi account, device bindings and member links

## Purpose

Serve adapters that use Mi Fitness account bindings or account-scoped member identities. Each adapter determines which capabilities its scale supports. Cloud report synchronization is specified in [Mi Fitness](../xiaomi-mi-fitness/spec.md).

## Requirements

### Requirement: Owned device selection

Binding discovery SHALL return owned devices matching the requested model and its binding validator. When reconfiguring a particular device, discovery SHALL also match its device ID.

#### Scenario: Mixed device directory

- **WHEN** a signed-in account lists several models and more than one device of the requested model
- **THEN** setup offers only eligible devices of that model and takes the binding for the selected device.

#### Scenario: Reconfigure an existing scale

- **WHEN** another owned scale of the same model is listed but the configured device ID is absent
- **THEN** discovery does not silently replace the configured binding with the other device's key.

### Requirement: Local collection with a device binding

Setup for an adapter supporting manual and account-based binding SHALL accept validated manual details or retrieve the selected device's binding through sign-in.

#### Scenario: Bluetooth only

- **WHEN** a user completes fresh setup with a valid binding and enables only Bluetooth
- **THEN** later local sessions can use the saved binding without enabling scheduled Mi Fitness queries.

### Requirement: Account-scoped member links

When an adapter provides an attributed Xiaomi identity, the integration SHALL resolve its account and virtual member together to the linked HA household member.

#### Scenario: Separate account namespaces

- **WHEN** an attributed report carries a virtual member identifier also used under another account
- **THEN** only the link for the reported account and virtual member can assign that weighing automatically.

### Requirement: Session removal

Explicitly disabling or removing the last cloud consumer of a Xiaomi session SHALL erase the saved Mi Fitness login.

#### Scenario: Switch to local collection

- **WHEN** a configured user disables the last active sync consumer
- **THEN** the reusable cloud session is removed and the scale's BLE binding remains usable.

#### Scenario: Routine reload

- **WHEN** an entry with sync enabled reloads
- **THEN** its saved cloud session remains available.

## Verification

[Device discovery](../../../custom_components/smart_scale/vendors/xiaomi/devices.py) · [Setup and binding tests](../../../tests/test_smart_scale_integration.py) · [Member identity tests](../../../tests/test_ble_history_members.py)
