# Link recognised identities from the panel

## Why

The remaining P2 findings of the dual-agent Impeccable critique, with accessibility out of scope at the user's request. A weighing the Xiaomi scale recognised but no member was linked to was neither unconfirmed nor owned: it appeared in no queue, the owner picker ticked "Pending" for it, and assigning it from the picker moved one weighing while every later weighing of that identity stayed unowned. One state also had four English names, history rows had no column labels and hid the "not linked" cue when the name was cut, and smaller issues skewed reports or wasted space.

## What Changes

- Three weighing states, treated as such: a member's, unconfirmed, and recognised but not linked. The picker ticks only the real state; for a recognised weighing, choosing someone opens their profile with the identity selected, so saving links it and the weighings follow.
- The action area lists recognised but unlinked identities next to unconfirmed weighings, with the closest member suggested.
- "Link Xiaomi member" on a history row preselects that weighing's identity.
- One English term, "Unconfirmed"; "Not linked" is its own badge.
- History has column labels (a body fat label on phones) and the whole row opens the details.
- New members have no default sex; muscle above standard is not shown as a warning; the data view drops scale values Main figures already shows; tile labels wrap; the settings dialog is anchored at the top instead of reserving a fixed height.

## Capabilities

### Modified Capabilities

- `household-panel` — Weighing states and identity linking; readable history.
- `composition-reports` — Segment tones.

## Impact

[picker-dialog.ts](../../../frontend/src/picker-dialog.ts) · [pending-list.ts](../../../frontend/src/pending-list.ts) · [history-list.ts](../../../frontend/src/history-list.ts) · [smart-scale-panel.ts](../../../frontend/src/smart-scale-panel.ts) · [member-form.ts](../../../frontend/src/member-form.ts) · [details-dialog.ts](../../../frontend/src/details-dialog.ts) · [report.ts](../../../frontend/src/report.ts) · [settings-dialog.ts](../../../frontend/src/settings-dialog.ts) · [styles.ts](../../../frontend/src/styles.ts) · panel catalogs
