# Link recognised identities from the panel

## Decisions

- The backend already marks a recognised but unlinked weighing as `person: null, pending: false, ms3001_identity: <id>`; the panel derives the third state from that, with no backend change.
- Linking reuses the member form's `IdentityChoice`: the form preselects the identity in the member's Mi Fitness field. After a save that carried a choice, the panel does not reopen the picker, because the link already decided the owner.
- Linking needs an administrator; for others the picker keeps assigning one weighing.
- The settings dialog keeps its tabs still by anchoring the dialog at the top (`margin-top`) instead of a minimum panel height, which left large empty areas.

## Verification

Running Home Assistant (ha-wechat-first-run), 1280 and 390 px. The instance has no members, so two members were added in the browser's memory only to check the action area, picker, link flow (Mi Fitness field preselected), row click, data view and settings anchoring (top 68 px on both tabs at 390 px); nothing was saved. `npm run check`, `npm run build`, `scripts/test.sh`, `openspec validate --all --strict`.
