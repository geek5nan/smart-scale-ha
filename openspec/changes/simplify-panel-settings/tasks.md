## 1. Implementation and acceptance

- [x] 1.1 Confirm navigation feedback before implementing the second round.
- [x] 1.2 Revise devices, data sources, accounts and members while preserving drafts and localized labels.
- [x] 1.3 Verify local-only and multi-scale cases, keyboard navigation and narrow layout on test HA.

## Verification

Chromium loaded the bundle and both catalogs served by test HA. Synthetic HA responses exercised two scale entries at 390 px in Chinese and 1440 px in English, and a 390 px local-only household. Checks covered keyboard tab navigation, keeping a draft across tabs, opening device actions, confirming the named scale before sign-out, and posting exactly one explicit source submission for the selected entry. Opening tabs and editing the draft produced no configuration requests. No real account, scale settings or members were modified.

## In-page settings walkthrough

Chromium exercised 390 px Chinese, 768 px English and 1440 px English layouts with two synthetic scales, plus a phone household with only an AFU. Checks covered navigation without a modal, opening the second scale's cloud settings, returning from member settings with the cloud draft intact, an explicit save scoped to the second entry, console errors and horizontal overflow. The test HA served the verified bundle. Real cloud credentials and devices were not used for these interaction tests.

### Review regression checks

With the FormData iterator throwing in Chromium, submit add, rename and confirmed removal against a synthetic Mi Fitness directory. Verify each request's fields and numeric types, and that controls become usable again. In a synthetic manual binding flow, return missing_device_id and different_device as device_id field errors; verify each localized message is visible and associated with the invalid input. Both checks passed.
