# Smart Scale specifications

The baseline describes observable behavior in the HA integration. Each specification links to its tests or build evidence. The changes below are proposed work from the beta review. Passing OpenSpec validation checks the documents; implementation progress lives in each change's task list.

## Capability index

### Home Assistant platform

| Capability | Scope |
| --- | --- |
| [Scale onboarding](specs/ha-onboarding/spec.md) | Connectable adapters, ESPHome proxies and HA entry constraints |
| [Household panel](specs/household-panel/spec.md) | Sidebar settings, member import navigation and accessible controls |
| [Household history](specs/household-history/spec.md) | Members, shared weight references, attribution, timeline and Weighed events |
| [Composition reports](specs/composition-reports/spec.md) | Panel trends and measurement details |
| [Privacy and diagnostics](specs/privacy-diagnostics/spec.md) | Config entry exports |
| [Distribution](specs/distribution/spec.md) | Release archive, panel bundle and translations |

### Supported scale models

Model capability IDs follow `scale-<brand>-<model>`. The `scale-` prefix is reserved for rules specific to that hardware model.

| Model | Rules |
| --- | --- |
| [Xiaomi MS3001 (XMTZC01YM)](specs/scale-xiaomi-ms3001/spec.md) | FE95 authentication, report and identity field decoding, electrode paths and V432 calculation |
| [AFU × Welland A1 (FG2508WB)](specs/scale-afu-fg2508wb/spec.md) | Discovery, multiple devices, lock detection, profile selection and foot-to-foot impedance |

### Vendor services

| Capability | Scope |
| --- | --- |
| [Xiaomi account](specs/xiaomi-account/spec.md) | Owned-device lookup by model and device ID, local binding setup, account-scoped household member links |
| [Mi Fitness](specs/xiaomi-mi-fitness/spec.md) | Optional cloud report synchronization, pending claims, readback and retry |

For another Xiaomi scale, specify the observed wire protocol, identity fields and calculation inputs under its model. Reference the account or cloud capabilities it actually uses. MS3001's FE95 handshake, virtual-ID encoding and V432 algorithm apply only to that adapter.

## Where to contribute

For a new scale, describe discovery, its connection protocol, profile writes and report decoding under `scale-<brand>-<model>`. Use household history for member IDs, shared weight references and measurement IDs. A Xiaomi adapter can also use account binding or Mi Fitness services when the hardware supports them.

For an existing scale, identify which module makes the decision. For example, the household matcher selects a member by weight, while the FG2508WB adapter writes the selected profile to the scale. For MS3001 deduplication, the adapter determines whether BLE and cloud observations represent the same measurement, while household history preserves its ID and assignment across reloads.

Start with the capability in the table below. Read its baseline and the proposed delta, then use the implementation and verification links in the design. Separate outcomes that can ship independently. When one outcome needs two modules, keep one change with a delta for each affected contract.

## Beta review changes

| Capability owner | Proposed change | Priority |
| --- | --- | --- |
| [household-panel](specs/household-panel/spec.md) | [Organize panel navigation](changes/organize-panel-navigation/proposal.md) | Round 1, household acceptance |
| [household-panel](specs/household-panel/spec.md) | [Simplify panel settings](changes/simplify-panel-settings/proposal.md) | Round 2, after navigation feedback |
| [composition-reports](specs/composition-reports/spec.md) | [Limit adult report labels](changes/limit-adult-report-labels/proposal.md) | Beta follow-up |
| [household-history](specs/household-history/spec.md) | [Page household history](changes/page-household-history/proposal.md) | Beta follow-up |
| [household-history](specs/household-history/spec.md) | [Preserve explicit pending ownership](changes/preserve-explicit-pending/proposal.md) | Beta follow-up |
| [household-history](specs/household-history/spec.md) | [Clarify household weight matching](changes/clarify-weight-matching/proposal.md) | Beta follow-up |

When archiving a change, move its index link to the dated archive or remove its row once the baseline covers it.

## Local workflow

Use Node 24 via fnm on the development Mac. For a one-off check with the same CLI version as CI:

```sh
fnm exec --using=24 npx --yes --package=@fission-ai/openspec@2.2.0 openspec validate --all --strict --no-interactive
```

For day-to-day commands, install the CLI in your development Node environment with `fnm exec --using=24 npm install --global @fission-ai/openspec@2.2.0`. See the [English workflow](../doc/en/development.md#spec-driven-development) or [中文开发流程](../doc/zh/development.md#规范驱动开发) for proposing, verifying and archiving a change. The runtime and firmware do not use this tool.
