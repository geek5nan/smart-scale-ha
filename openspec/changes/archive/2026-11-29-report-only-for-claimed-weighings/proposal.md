# Report only for claimed weighings

## Why

A dual-agent Impeccable critique (24/40) found two P1 issues. A weighing nobody had claimed still got a full report: a body score, "Worth a look: Weight obese" in red and a −34 kg target, computed for an unknown sex and age with height back-derived from BMI. And "Add or link from Mi Fitness" opened a settings checklist with a pre-ticked box and a generic Save that then asked for a Xiaomi QR sign-in without warning. The same review caught a regression from the previous polish: the member form scrolled sideways at 390 px.

## What Changes

- An unclaimed weighing shows its measurements only, with a prompt to choose who weighed. Scores, verdicts, suggested changes and the scale's judgement parameters wait until it is claimed.
- A claimed report names what is outside its range without labelling the person, shows the score out of 100, and puts the "not medical advice" line beside the score; the range sources note is no longer 11 px.
- Importing Mi Fitness members is its own step that says what is read and that a QR sign-in may follow; the settings checklist keeps a "Save and read members" label when the box is ticked by hand.
- Long inline actions wrap, and paired fields align on their inputs.

## Capabilities

### Modified Capabilities

- `composition-reports` — Reports need an owner; neutral report headline.
- `household-panel` — Focused member import; no sideways scroll in the member form.

## Impact

[report.ts](../../../frontend/src/report.ts) · [details-dialog.ts](../../../frontend/src/details-dialog.ts) · [source-settings.ts](../../../frontend/src/source-settings.ts) · [styles.ts](../../../frontend/src/styles.ts) · panel catalogs
