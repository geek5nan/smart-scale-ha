# Polish the household panel

## Why

An Impeccable review of the panel in a running Home Assistant (English and Chinese, 1280 px and 390 px) found that the member form did not open in English, weighing rows hid the weight on phones and cut member names on desktops, the settings dialog jumped between tabs, data source options had no explanation, and long weighing details could only be closed from the bottom.

## What Changes

- Name months through the browser's locale instead of a catalog entry, and reject computed leftovers in the panel catalogs.
- Lay out weighing rows so the reading and the details action stay visible at every width, with the full owner name available when it is shortened.
- Keep the settings dialog's size and position when switching tabs, and keep tab labels on one line.
- Explain each data source option under its checkbox.
- Give weighing details a close control in its header, and drop empty separators from the report summary.
- Align the member form's optional month and suggestion actions with the rest of the form.

## Capabilities

### Modified Capabilities

- `household-panel` — Panel text in every language, readable weighing rows, stable settings, explained sources, reachable close.

## Impact

[member-form.ts](../../../frontend/src/member-form.ts) · [settings-dialog.ts](../../../frontend/src/settings-dialog.ts) · [source-settings.ts](../../../frontend/src/source-settings.ts) · [details-dialog.ts](../../../frontend/src/details-dialog.ts) · [report.ts](../../../frontend/src/report.ts) · [history-list.ts](../../../frontend/src/history-list.ts) · [styles.ts](../../../frontend/src/styles.ts) · panel catalogs · [test_registry.py](../../../tests/test_registry.py)
