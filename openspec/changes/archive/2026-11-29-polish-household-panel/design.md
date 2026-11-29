# Polish the household panel

## Context

Operate surface inside Home Assistant: scanability, native expectations and the HA theme outrank expression. The incumbent look (HA tokens, Material-like controls) is kept; this change refines it.

## Decisions

- Month names come from `Date.prototype.toLocaleString` with the user's language, so no catalog entry is needed; the catalog test rejects computed leftovers.
- Weighing rows use `minmax(0, 1fr)` for the owner track so long names shrink instead of widening the grid; readings and the details action use content-sized tracks. The full owner name is the button's `title`.
- The settings dialog reserves a minimum panel height for its largest tab, and tabs stretch across the dialog with labels that do not wrap.
- Source option hints live in the panel catalogs next to their labels.
- Weighing details get an icon close button in the header; the footer close stays for keyboard order.
- The optional birth month is a select beside the year, as in the rest of the form's paired fields; suggestion actions align with the fields they fill.

## Verification

Screenshots of the overview, settings tabs, member form and weighing details in English and Chinese at 1280 × 1100 and 390 × 844 in a running Home Assistant; the Impeccable detector over the changed files; `npm run check`, `npm run build` and the Python suite.

## Implementation and verification entry points

[member-form.ts](../../../frontend/src/member-form.ts) · [settings-dialog.ts](../../../frontend/src/settings-dialog.ts) · [source-settings.ts](../../../frontend/src/source-settings.ts) · [details-dialog.ts](../../../frontend/src/details-dialog.ts) · [styles.ts](../../../frontend/src/styles.ts) · [test_registry.py](../../../tests/test_registry.py)
