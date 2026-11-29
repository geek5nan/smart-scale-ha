# Body composition and reports

## Purpose

Present the available metrics for a selected weighing in the household panel.

## Requirements

### Requirement: Report details

The panel SHALL expose member trends and individual weighing details from the household timeline.

#### Scenario: Inspect a weighing

- **WHEN** a user opens a supported weighing in history
- **THEN** the detail action returns its measurement and available report parameters.

## Verification

[test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
