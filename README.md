# Smart Scale for Home Assistant

[English](./README.md) | [简体中文](./doc/README_zh.md)

Read body scales directly in Home Assistant (HA): every weighing is recorded and filed under a household member, with trends and body composition reports in a “Body scale” sidebar panel. Data comes over Bluetooth on your own network, with no cloud required.

> This is a beta, still being tested on real hardware.

## Supported scales

| Scale | Model | Notes |
| --- | --- | --- |
| Xiaomi 8-Electrode Body Composition Scale | XMTZC01YM | Eight electrodes, segmental data for limbs and trunk, heart rate; optional Mi Fitness sync |
| AFU × Welland A1 body scale | FG2508WB | HA recognises who stepped on by weight and works out body fat and more |

Go by the model on the scale's nameplate. Other models with similar names are not supported yet, such as the Mijia 8-Electrode Body Composition Scale S800 (MJTZC04YM, released in 2025) or the Boohee B1 offered alongside the AFU A1. Reports are welcome. Xiaomi 8-electrode scales sold outside mainland China (in Taiwan, for example) are usually the mainland version; if the nameplate says XMTZC01YM, it works.

## Getting started

1. **Set up a Bluetooth proxy**: put an ESP32 board near the scale and flash it as an ESPHome Bluetooth proxy from your browser; see [Bluetooth proxy](./doc/en/bluetooth-proxy.md). Skip this if your HA machine is next to the scale and has Bluetooth.
2. **Install the integration**: see below.
3. **Add a scale**: Settings > Devices & services > Add integration > Smart Scale; see [Xiaomi scale](./doc/en/xiaomi.md) and [AFU scale](./doc/en/afu.md).
4. **Add household members** in the “Body scale” panel; see [Household members and the panel](./doc/en/household.md).

[![Add Smart Scale to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=smart_scale)

## Installation

Requires HA 2026.11 or later.

**HACS (recommended)**

[![Open Smart Scale in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=geek5nan&repository=smart-scale-ha&category=integration)

Or by hand: HACS > ⋮ (top right) > Custom repositories, enter `https://github.com/geek5nan/smart-scale-ha` with type Integration. Then search for Smart Scale, download it and restart HA.

**Manual**

Download `smart_scale.zip` from [Releases](https://github.com/geek5nan/smart-scale-ha/releases), unzip it into `custom_components/smart_scale/` in your HA configuration folder, and restart HA.

> Don't copy the source from the repository: the panel has to be built, and only the release archive includes it.

## Documentation

- [Bluetooth proxy](./doc/en/bluetooth-proxy.md)
- [Xiaomi 8-Electrode Body Composition Scale](./doc/en/xiaomi.md)
- [AFU × Welland A1 body scale](./doc/en/afu.md)
- [Household members and the panel](./doc/en/household.md)
- [Development](./doc/en/development.md)

## Privacy and security

- Your Xiaomi password is never stored. A Xiaomi sign-in is kept only while “Sync with Mi Fitness” is on, so it can be renewed automatically; turning sync off or removing the Xiaomi entry erases it.
- The Xiaomi scale's Bluetooth key and the Xiaomi sign-in are stored in plain text in HA's configuration folder. Keep that folder and its backups safe.

## License and disclaimer

[MIT](./LICENSE). This project is not affiliated with Xiaomi, Yunmai, Chipsea, Ant Group or Welland, and contains no vendor code or binaries.
