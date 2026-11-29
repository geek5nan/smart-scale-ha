# Body composition and reports

## Purpose

Present the available metrics for a selected weighing in the household panel.

## Requirements

### Requirement: Report details

The panel SHALL expose member trends and individual weighing details from the household timeline.

#### Scenario: Inspect a weighing

- **WHEN** a user opens a supported weighing in history
- **THEN** the detail action returns its measurement and available report parameters.

### Requirement: Reports need an owner

The panel SHALL show a composition report, score, reference-range verdicts or suggested changes only for a weighing assigned to a household member. An unclaimed weighing SHALL show its measured values and a way to choose who weighed.

#### Scenario: Unclaimed weighing

- **WHEN** a user opens the details of a weighing that belongs to no member
- **THEN** the details list its measurements, omit the body score, level codes and suggested changes, and offer to choose who weighed.

#### Scenario: Claimed weighing

- **WHEN** a user opens the details of a weighing assigned to a member
- **THEN** the report uses that member's sex, age and height for its ranges.

### Requirement: Neutral report headline

A report headline SHALL name the figures outside their reference range without labelling the person, and SHALL state that the report is for reference only next to the score.

#### Scenario: Figures outside the range

- **WHEN** weight and BMI are above their ranges
- **THEN** the headline reads as figures outside the reference range, and the bars below carry the band names.

## Verification

[test_smart_scale_integration.py](../../../tests/test_smart_scale_integration.py)
