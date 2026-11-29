# Bluetooth proxy

[English](./bluetooth-proxy.md) | [简体中文](../zh/bluetooth-proxy.md) · ← [Back to README](../../README.md)

HA connects to the scales over Bluetooth. Your HA machine is usually too far from the scale, or has no Bluetooth at all (a NAS or a virtual machine), so you put an ESPHome Bluetooth proxy near the scale: an ESP32 board that relays Bluetooth to HA over Wi-Fi.

## What you need

- An ESP32 board with Bluetooth: ESP32, ESP32-C3, ESP32-S3 or ESP32-C6. The ESP32-S2 has no Bluetooth and won't work.
- A USB cable that carries data.
- A USB charger to power it. Place the board 1–3 m from the scale.

## Flashing

For the AFU scale, the official web installer is enough. **The Xiaomi scale needs a firmware you build yourself** (see below): the stock proxy opens every first connection at a 7.5 ms interval, which this scale never answers.

Official web installer, with nothing to configure:

1. Open [ESPHome Bluetooth Proxy](https://esphome.io/projects/?type=bluetooth) in Chrome or Edge.
2. Connect the board over USB, choose its type (for plain boards: Generic ESP32, ESP32-C3, ESP32-S3 or ESP32-C6) and click Install.
3. Enter your Wi-Fi details when asked.

When a new version comes out, HA offers a firmware update you can install with one click.

### Build it yourself (required for the Xiaomi scale)

Also useful to encrypt the API or choose a device name. Create a device with the ESPHome Device Builder add-on in HA or with the ESPHome command line, using this configuration (an ESP32-C6 here). The `external_components` block swaps in a `bluetooth_connection` that, after two 7.5 ms attempts to a device fail with `0x3e`, opens that device with ESPHome's slower MEDIUM interval (8.75–11.25 ms); other devices connect as before. It is built on ESPHome 2026.11, so use ESPHome 2026.11.x. The same change is proposed upstream in [esphome/esphome#23518](https://github.com/esphome/esphome/pull/23518); once it ships in an ESPHome release, the `external_components` block is no longer needed.

```yaml
esphome:
  name: home-ble-proxy
  friendly_name: Home Bluetooth Proxy

esp32:
  variant: esp32c6      # esp32 for a plain ESP32, esp32s3 for S3, esp32c3 for C3
  framework:
    type: esp-idf

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password

logger:

api:
  encryption:
    key: !secret api_encryption_key   # generate with: openssl rand -base64 32

ota:
  - platform: esphome
    password: !secret ota_password

esp32_ble_tracker:

bluetooth_proxy:
  active: true          # the scales need connections

external_components:   # for the Xiaomi scale
  - source: github://geek5nan/esphome@bluetooth-relaxed-conn-fallback-2026.11
    components: [bluetooth_connection]
```

In the proxy's log, the Xiaomi scale's second failed attempt shows `Link not established at FAST twice, next attempt uses MEDIUM`, and the next one shows `Opening with MEDIUM parameters` followed by `Connection open`. This happens once after each restart of the proxy, so the first weighing after one takes about half a minute to reach HA; later ones connect at once.

## Adding it to HA

Once the board is on Wi-Fi, go to Settings > Devices & services; it shows up under Discovered. Click Add. HA then uses it for nearby Bluetooth devices automatically; there is nothing else to set up.

To check it works, stand on the scale and look at the advertisement monitor under Settings > Devices & services > Bluetooth. The Xiaomi scale appears as `Xiaomi 8-Electrode Scale`; the AFU scale as `AFU-WL-TZ-A1` or just a Bluetooth address. A signal stronger than -85 dBm is reliable.

## FAQ

**The scale won't connect?**
A scale accepts only one connection at a time. Close the Mi Fitness app on your phone, and if another HA also has this scale, disable it there first.

**The Xiaomi scale is seen but never connects, and the proxy log repeats `0x3e` and `Connection open failed, status=133`?**
The proxy runs stock firmware. Build it yourself with the `external_components` block above.

**The AFU scale says it's connected, but HA gets nothing?**
Power-cycle the Bluetooth proxy.

**How many proxies do I need?**
One is enough. Each proxy can hold 3 Bluetooth connections at once; if other connected devices in your home (a lock, say) use them up, add another and HA picks one automatically.
