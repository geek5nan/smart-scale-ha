# Report only for claimed weighings

## Decisions

- `report()` returns null without an owner, so the details dialog falls back to its data view; the view adds a claim prompt that opens the owner picker and filters parameters matching `JUDGEMENTS` (scores, controls, level and balance codes, body age, recommended intake, standard weight, body shape).
- Import mode is panel state in `ss-source-settings`, set by `importOnce` or `selectImport()`, cleared after a successful read or by "Other data source settings". It submits the current flow values with `read_directory_once`, so other sources are unchanged.
- The previous polish (`2026-11-29-polish-household-panel`) aligned inline actions with `nowrap` inherited from `.btn`; they now wrap.

## Verification

Running Home Assistant (ha-wechat-first-run), English and Chinese, 1280 and 390 px: unclaimed details, import step and its way back, member form scroll width (356 = 356). The claimed report was rendered with an in-memory owner in the browser only, since adding a member would change the instance's first-run state. `npm run check`, `npm run build`, `scripts/test.sh`, `openspec validate --all --strict`.
