## ADDED Requirements

### Requirement: Age-appropriate reference labels

Adult classifications SHALL be shown only when the member was known to be an adult on the date of measurement.

#### Scenario: Historical child measurement

- **WHEN** the member is an adult today but was under 18 when measured
- **THEN** the report can show weight and numerical BMI without adult range labels or a conclusion derived from those ranges.

#### Scenario: Unknown age

- **WHEN** a report can be opened but its owner's age is unknown
- **THEN** the adult classifications are omitted.
