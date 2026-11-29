# Development

[English](./development.md) | [简体中文](../zh/development.md) · ← [Back to README](../../README.md)

## Getting started

You need [uv](https://docs.astral.sh/uv/). The tests install Home Assistant Core and its Bluetooth stack in a throwaway environment; no real scale, Bluetooth or network is needed:

```bash
git clone https://github.com/geek5nan/smart-scale-ha.git
cd smart-scale-ha
scripts/test.sh                                   # all tests
scripts/test.sh tests.test_afu_session            # one module
```

The panel is written in TypeScript with [Lit](https://lit.dev/). Its source is in `frontend/src/`, bundled by esbuild into `custom_components/smart_scale/frontend/smart-scale-panel.js` (not committed). You need Node (the version is in `frontend/.node-version`; [fnm](https://github.com/Schniz/fnm) manages it nicely):

```bash
cd frontend
npm ci
npm run build    # bundle once, in a few tens of milliseconds
npm run watch    # rebundle on every change
npm run check    # TypeScript type check
```

Python-only changes need no Node.

To try it in a real Home Assistant, build the panel, then copy or symlink `custom_components/smart_scale` into `config/custom_components/` of a test Home Assistant and restart it. A separate test instance (in Docker, for example) with an ESPHome Bluetooth proxy over the network works well; the test machine needs no Bluetooth of its own. A scale accepts one connection at a time, so disable it in your main Home Assistant while testing.

Pushes and pull requests run the Python tests, the panel type check and build, [hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/) and HACS validation in GitHub Actions. Publishing a release runs a workflow that builds the panel and attaches the whole integration as `smart_scale.zip`, which is what HACS installs.

For a pre-release installation, download the `smart-scale-test-package` artifact from a successful CI run. Extract the enclosed `smart_scale.zip` into `config/custom_components/smart_scale/` and restart the test instance.

## Contributing

The repository follows [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow):

1. Branch off the latest `main`, named for what it does, such as `feat/…`, `fix/…` or `docs/…`.
2. Commit, push the branch and open a pull request.
3. Once CI passes, merge it into `main` with Create a merge commit; the branch is then deleted.

Every merge creates a merge commit: no fast-forward and no squash, so each pull request keeps its commits and its boundary in the history. Merge locally with `git merge --no-ff`, or set `git config merge.ff false` in the repository; update `main` from the remote with `git pull --ff-only` (`git config pull.ff only`).

`main` is always releasable. To release, create a release on `main` (a tag such as `v0.2.0`); the release workflow builds the panel and attaches `smart_scale.zip`.

## Spec-driven development

Read the [capability index and proposal queue](../../openspec/README.md) before changing a scale protocol, member attribution, history or another public behavior. The specifications link to their verification evidence. The active change describes the desired behavior and its acceptance scenarios.

From the repository root, run `openspec list` and `openspec status --change <name>` to find existing work. For a new behavior, run `openspec new change <verb-noun>`, then use `openspec instructions proposal --change <verb-noun>` to start its proposal. Write the delta, design and tasks, then run `openspec validate --all --strict --no-interactive`. Implement and verify the scenarios on the feature branch. Once the tasks pass, run `openspec archive <verb-noun>` and review the updated baseline in the PR. CI uses OpenSpec 2.2.0.

## Architecture

```mermaid
flowchart LR
  subgraph brands["registry.py: one Brand per kind of config entry"]
    afu["scales/afu_fg2508wb"]
    mi["scales/xiaomi_ms3001"]
    hh["household"]
  end
  afu -- records --> store["core/measurements<br/>Home Assistant decides the owner"]
  mi -- "the scale's own records" --> src["timeline source"]
  store --> timeline["core/timeline<br/>weighings from every scale"]
  src --> timeline
  timeline --> matching["core/matching<br/>recognition by weight"]
  timeline --> panel["panel, member entities"]
  store --> bodycomp["core/bodycomp<br/>body composition"]
```

- **Brands (`brand.py`, `registry.py`)**: each kind of config entry is a `Brand`: its setup, entity platforms, config flow, which devices may be deleted, and the names of its weighing sources. The integration's shared files (`__init__.py`, `config_flow.py`, `sensor.py`, `binary_sensor.py`) only read the registry and know nothing about particular scales.
- **Weighings**: a scale without its own list of people (like the AFU) hands each weighing to `core/measurements`, where Home Assistant decides the owner, and recognition by weight, body composition and the panel work with no further code. A scale that keeps its own records and recognises people itself (like the Xiaomi) registers a source with `core/timeline`. The panel, member entities and recognition all read weighings from every scale through `timeline`.
- **Household (`household/`, `core/people.py`)**: the member list, member entities, actions and the panel.

Layout:

- `__init__.py`, `config_flow.py`, `sensor.py`, `binary_sensor.py`, `platform.py`: dispatch to brands through the registry.
- `brand.py`, `registry.py`: what a brand is, and the list of them.
- `i18n.py`, `errors.py`: backend text and errors shown to users; see “Languages and translations”.
- `diagnostics.py`: “Download diagnostics” on a config entry.
- `core/`: household members, recognition by weight, measurement records, body composition, `timeline`.
- `household/`: the household entry, member entities, actions, panel registration.
- `scales/afu_fg2508wb/`: AFU × Welland A1: `protocol.py` (frame parsing), `session.py` (connecting and one weighing), `flow.py` (discovery and adding), `sensor.py`, `binary_sensor.py`.
- `scales/xiaomi_ms3001/`: Xiaomi 8-electrode scale: Bluetooth protocol, report parsing, Mi Fitness sync, claims, uploads, and the `v432/` body composition model.
- `vendors/xiaomi/`: shared by Xiaomi scales: account sign-in (QR, password, SMS) and token renewal, the Mi Fitness API, members and virtual members, bound-device lookup, and the sign-in steps of the config flow.
- `custom_components/smart_scale/frontend/i18n/`: text for the panel and backend labels; the built panel lands in this folder too.
- `frontend/src/`: the panel source, one Lit component per file:
  - `smart-scale-panel.ts`: the root: loads data, runs actions, manages dialogs;
  - `context.ts`: the `Ctx` handed to components (data, text, helpers and actions), replaced only when the data or language changes, so components re-render only when they need to;
  - `pending-list.ts`, `member-card.ts`, `trend-chart.ts`, `history-list.ts`: weighings to confirm, member cards, trends, history;
  - `details-dialog.ts`, `report.ts`, `member-form.ts`, `picker-dialog.ts`, `confirm-dialog.ts`: dialogs, built on `ModalDialog` in `widgets.ts` (a native `<dialog>`);
  - `styles.ts`, `format.ts`, `i18n.ts`, `types.ts`: shared styles, formatting and icons, text loading, data types.

## Implementation details

**AFU scale**
- When someone steps on, the scale lights up and advertises as an iBeacon, and HA connects. Once the weight locks, HA picks a person by weight and writes their profile to the scale, which returns two foot-to-foot impedance readings about 8 seconds later. If nobody matches, an extreme profile is written so the displayed body fat is obviously wrong, and the weighing goes to Pending.
- Recognition uses each member's latest weighing on either scale, or the reference weight before the first. The tolerance is 2 kg or 3%, whichever is larger, widened by 0.5 kg per week beyond the first since the last weighing, up to 4 kg more. If two people are within tolerance, the weighing stays pending.
- Each weighing stores weight, both impedance readings and battery. Body composition is not stored: it is computed from the assigned member's current profile with the Segal (1988) equations, so it updates when the profile or owner changes; under 18 only weight and BMI are given.
- An abnormal high-to-low frequency impedance ratio, or a reading more than 20% away from the member's last two or more, marks it suspicious and only the weight is published. Zero impedance within about 4 seconds usually means socks or feet off the electrodes.

**Xiaomi scale**
- Each report names the identity the scale recognised (the bound account or one of its virtual members). Bluetooth reports and Mi Fitness records share these identities, so the person is known even without sync.
- Once assigned, full body composition is computed locally from the 12 impedance readings with the V432 model, using the member's sex, age and height. Without impedance, or outside the model's range (18–99 years, 90–220 cm, 20–150 kg), only weight and BMI are given.
- V432 is an independent implementation written for interoperability with the user's own scale; it contains no Xiaomi, Yunmai or Chipsea code. Checked against the scale's V432 output: of 4,000 random inputs, 3,367 matched on all 57 outputs and both sides rejected the other 633. Without `v432/` the integration still works and those weighings show only weight and BMI.
- Sync reads the last 30 days the first time, then from 2 days before the previous sync. The same weighing can be timestamped minutes apart on each side, so duplicates are matched by the 12 impedance readings and weight; weight-only records match on the same weight within 10 minutes.
- Once a phone or HA has read a report over Bluetooth, the scale stops uploading it. With upload on, Bluetooth weighings taken after it was turned on, within 7 days, assigned to someone and not yet in Mi Fitness are uploaded after each sync and read back; unconfirmed uploads are never resubmitted. Uploading needs the scale's serial, read from a record the scale uploaded itself.

## Adding a scale

Use `scales/afu_fg2508wb/` as the template:

1. **Capture and write the protocol**: record the scale's advertisements and GATT traffic with nRF Connect or bleak, and write `protocol.py` as pure functions (bytes in; weight, impedance and so on out), unit-tested with synthetic frames in the same layout (see `tests/test_afu_protocol.py`).
2. **The weighing flow**: in `session.py`, find the scale through Home Assistant's Bluetooth callbacks, connect with `bleak_retry_connector.establish_connection`, and hand each finished weighing to a callback. Test it by replaying frames in the order the scale sends them through a fake client, built from invented values (see `tests/test_afu_session.py` and `tests/afu_frames.py`).
3. **Record weighings**: give `core/measurements` a record with `{"scale": "<brand>:<address>", "measured_at", "weight_kg", "person", "impedance", ...}`. Recognition, body composition, the panel and member entities then just work. If the scale recognises people itself and keeps its own records, register a `core/timeline` source instead (see the Xiaomi scale).
4. **Config flow**: write a mixin in `flow.py` with `async_step_bluetooth` (discovery) and a step for adding the scale by hand.
5. **Entities**: the scale's own device and entities (weight, battery, online and so on) go in `sensor.py` and `binary_sensor.py`.
6. **Register the brand**: define `BRAND = Brand(...)` in the package's `__init__.py` and add one line to `registry.py`.
7. **Discovery**: add a matcher on the advertised name or manufacturer data to `bluetooth` in `manifest.json`, with a matcher test (see `tests/test_afu_discovery_matcher.py`).
8. **Text**: in `strings.json` and `translations/*.json`, add the config steps, `config.step.user.menu_options.<add step>` and device names, plus `config.abort.<model>_no_options` if there is no reconfigure step. In `custom_components/smart_scale/frontend/i18n/*.json`, add the source label under `backend.sources` and the entry title under `backend.titles`. `tests/test_registry.py` checks that these are complete.
9. **Docs**: add a page to `doc/en/` and `doc/zh/`, and update “Supported scales” in both READMEs.

## Languages and translations

- Code, comments, logs, internal exceptions and tests are in English only. `tests/test_registry.py` checks that no Chinese appears outside translation files.
- What Home Assistant can translate lives in `strings.json` and `translations/*.json`: the config flow, entity and device names, action descriptions, and errors shown to users (`exceptions`). `strings.json` matches `zh-Hans.json`. Raise errors meant for users with `errors.error("<key>", name=value)`.
- The panel's text, and backend text Home Assistant's translations cannot carry (entry titles, identity labels, source labels, notifications), lives in `custom_components/smart_scale/frontend/i18n/<language>.json`. The panel loads it in the user's language; the backend reads it in Home Assistant's language with `i18n.text(hass, "<key>")`. `{0}`, `{1}` are placeholders.
- To add a language, copy and translate `translations/en.json` and `custom_components/smart_scale/frontend/i18n/en.json`, then list it in `i18n.py` and `frontend/src/i18n.ts`.

## Debugging

**Logs**: choose “Enable debug logging” in the ⋮ menu on the integration page, reproduce the problem, then turn it off to download the log. Or put it in `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.smart_scale: info                          # the outcome of each weighing
    custom_components.smart_scale.scales.afu_fg2508wb: debug     # AFU: connections, frames, lock, impedance
    custom_components.smart_scale.scales.xiaomi_ms3001: debug    # Xiaomi: Bluetooth reads, sync, claims
    custom_components.smart_scale.vendors.xiaomi: debug          # Xiaomi account and Mi Fitness API
```

The `logger.set_level` action changes levels without a restart.

**Bluetooth**: “Settings > Devices & services > Bluetooth” shows the proxies, the advertisement monitor and connection slots. If a scale you are standing on does not appear in the advertisement monitor, the problem is the proxy or the distance; if it appears but cannot be connected, another central (a phone app, another Home Assistant) usually holds the connection.

**Diagnostics**: “Download diagnostics” in a config entry's ⋮ menu exports the entry's settings, devices, and counts of weighings by source and status. It leaves out Bluetooth keys, accounts, device IDs and addresses, as well as member names, readings and measurement times. Attach it to an issue as is.

**Replays**: replaying a weighing in a test is much faster than stepping on the scale again and again. Frames in the repository are synthetic: real captures carry weights, impedance and other health data, so keep them local and never commit them. To check a decoder against your own scale, save captures outside the repository and compare them with the scale's display in a throwaway script or test; then write the test with invented values built like `tests/afu_frames.py`.

**Panel**: always verify changes in a real Home Assistant page. The Home Assistant frontend replaces form-collection iterators, so code that works in a standalone page can fail inside Home Assistant. The bundle has a source map, so browser developer tools show the TypeScript source. The panel URL carries a content hash: after `npm run watch` rebuilds, restart Home Assistant and reload the page; if you only replaced the bundle without a restart, force-reload.
