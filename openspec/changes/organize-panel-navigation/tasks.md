## 1. Implementation and acceptance

- [x] 1.1 Implement localized navigation, result summary and empty states.
- [x] 1.2 Separate and bound review actions; preserve existing assignment and undo behavior.
- [x] 1.3 Build and exercise synthetic records at phone and desktop widths; validate OpenSpec.
- [ ] 1.4 Collect first-round feedback on the verified test HA build.

## Acceptance evidence

The local Chromium fixture used 52 pending weights, seven records sharing an unlinked identity, one assigned weighing and two members. At 390 by 844 and at 1440 by 900, check the latest result on Overview. Open To review, verify one identity group and five individual rows, then load ten more. Open the identity picker and verify its seven-record scope. Open a single weighing and verify the individual assignment dialog. Open History and press Home on its tab to return to Overview. Remove all fixture data and check the first-member action and empty review tab.

Both viewport checks passed. The first member card started at y=401 and y=411 respectively. TypeScript, the frontend bundle and 124 backend tests passed. The test HA served a byte-identical panel bundle after restart. Household acceptance is pending.

### Compact overview follow-up

Household feedback identified excessive height above the member cards. The latest result now opens details from a compact row, and To review displays the number of actions. With two members, 52 pending weighings, one unlinked identity and a latest result including body fat, the first card started at y=247 on 390×844 and y=236 on 1440×900. Both review flows and the empty-household check passed.

### Member-first overview

The latest result now lives in History. A synthetic scale and two members were exercised at 390 and 1440 CSS pixels. The first member card started at y=176 and y=180 respectively. The scale status stacked below the members on the phone and occupied the right column on desktop. A simulated HA connection update reached both Overview and Devices, and Manage devices opened the Devices tab.
