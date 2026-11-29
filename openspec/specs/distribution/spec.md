# Distribution

## Purpose

Deliver an installable HA integration with its compiled panel and translation files.

## Requirements

### Requirement: Release archive

The release build SHALL package the integration at the root of smart_scale.zip with its compiled panel and runtime translations.

#### Scenario: Install a release

- **WHEN** a tagged release is packaged for HACS or manual installation
- **THEN** the zip contains manifest.json, frontend/smart-scale-panel.js and frontend/i18n assets at paths relative to the component directory.

### Requirement: Translations

The integration SHALL ship English and Simplified Chinese labels for the supported brands and the panel.

#### Scenario: New label

- **WHEN** a panel translation key is introduced
- **THEN** the same key exists in both runtime translation catalogs.

### Requirement: Public fixtures

Tracked examples and tests SHALL use synthetic health data and synthetic device packets.

#### Scenario: Publish a protocol regression test

- **WHEN** a test needs a valid locked-weight or impedance frame
- **THEN** its fixture uses invented values and a valid checksum without a real person's measurements or real capture metadata.

## Verification

[test_registry.py](../../../tests/test_registry.py) · [release workflow](../../../.github/workflows/release.yml)
