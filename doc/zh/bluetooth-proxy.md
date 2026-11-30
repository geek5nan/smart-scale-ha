# 蓝牙代理

[English](../en/bluetooth-proxy.md) | [简体中文](./bluetooth-proxy.md) · ← [返回 README](../README_zh.md)

HA 要通过蓝牙连接秤。HA 主机通常离秤太远，或者本身没有蓝牙（比如 NAS、虚拟机），所以需要在秤附近放一个 ESPHome 蓝牙代理：一块 ESP32 开发板，通过 Wi-Fi 把蓝牙转给 HA。

## 准备

- 一块带蓝牙的 ESP32 开发板：ESP32、ESP32-C3、ESP32-S3、ESP32-C6 都可以。ESP32-S2 没有蓝牙，不能用。
- 一根能传数据的 USB 线。
- 一个 USB 充电头，用来长期供电。板子放在离秤 1–3 米的地方。

## 刷机

阿福秤用官方网页刷机就可以。**小米秤需要自己编译固件**（见下文）：原版代理每次首次连接都用 7.5 ms 的连接间隔，这台秤从不响应。

官方网页刷机，不需要写任何配置：

1. 用 Chrome 或 Edge 打开 [ESPHome Bluetooth Proxy](https://esphome.io/projects/?type=bluetooth)。
2. 用 USB 连上开发板，选择板子型号（普通开发板选 Generic ESP32、ESP32-C3、ESP32-S3 或 ESP32-C6），点安装。
3. 按提示填写 Wi-Fi。

以后有新版本时，HA 会提示更新固件，点一下就能升级。

### 自己编译（小米秤必须）

需要 API 加密或自定义设备名时也用这种方式。用 HA 的 ESPHome Device Builder 加载项或 ESPHome 命令行新建设备，配置如下（以 ESP32-C6 为例）。其中 `external_components` 换用一个改过的 `bluetooth_connection`：某个设备连续两次用 7.5 ms 连接、都因 `0x3e` 失败后，就改用 ESPHome 较慢的 MEDIUM 间隔（8.75–11.25 ms）连接它，其他设备的连接方式不变。它基于 ESPHome 2026.11，请用 ESPHome 2026.11.x 编译。同样的改动已经提交给上游（[esphome/esphome#23518](https://github.com/esphome/esphome/pull/23518)），等它进入 ESPHome 正式版后，就不再需要 `external_components` 这一段。

```yaml
esphome:
  name: home-ble-proxy
  friendly_name: Home Bluetooth Proxy

esp32:
  variant: esp32c6      # 普通 ESP32 写 esp32，S3 写 esp32s3，C3 写 esp32c3
  framework:
    type: esp-idf

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password

logger:

api:
  encryption:
    key: !secret api_encryption_key   # 用 openssl rand -base64 32 生成

ota:
  - platform: esphome
    password: !secret ota_password

esp32_ble_tracker:

bluetooth_proxy:
  active: true          # 秤需要连接，必须开启

external_components:   # 小米秤需要
  - source: github://geek5nan/esphome@bluetooth-relaxed-conn-fallback-2026.11
    components: [bluetooth_connection]
```

代理日志里，小米秤第二次连接失败时会显示 `Link not established at FAST twice, next attempt uses MEDIUM`，下一次显示 `Opening with MEDIUM parameters`，随后是 `Connection open`。代理每次重启后都要这样走一遍，所以重启后的第一次连接要 30–40 秒。如果连上之前你已经下秤，这次称重就进不了 HA；再称一次，几秒内就能连上。

## 添加到 HA

板子连上 Wi-Fi 后，打开 设置 > 设备与服务，「已发现」里会出现它，点添加。之后 HA 会自动用它连接附近的蓝牙设备，不需要其他设置。

想确认能用：站到秤上，在 设置 > 设备与服务 > Bluetooth 的广播监视器里应该能看到秤。小米秤的名字是 `Xiaomi 8-Electrode Scale`，阿福秤显示为 `AFU-WL-TZ-A1` 或一串蓝牙地址。小米秤的信号最好在 -80 dBm 以上：它连接后要来回好几轮完成登录，信号一弱最先出问题。阿福秤在 -85 dBm 左右仍能用。

## 常见问题

**秤连不上？**
一台秤同一时间只能连一个设备。关掉手机上的小米运动健康 App；如果另一套 HA 也加了这台秤，先在那边停用。

**小米秤能在广播里看到，但一直连不上，代理日志反复出现 `0x3e` 和 `Connection open failed, status=133`？**
代理用的是原版固件。按上面的配置加上 `external_components`，自己编译。

**小米秤称完了，蓝牙图标一直闪，HA 却没有数据？**
连接建好之前这次称重就结束了，代理重启后的第一次称重常见这种情况（见上文）。再称一次即可。只要秤还醒着，HA 就会继续重连（每试 3 次停 1 分钟），下一次称重就能记录下来。

**小米秤连上后又断开，或者信号很弱？**
先把集成更新到 0.1.3 或更高版本。人站在秤上会挡掉一大截信号，而秤自己要求的连接只要 0.9 秒收不到包就会断开。0.1.3 起，集成在连接期间把这个时限保持在 32 秒，连接能撑过整个称重，你下秤后结果照样会传过来。这用的是 ESPHome 官方接口，代理不需要额外改动。

如果还是会断，把代理挪近一些，和秤之间不要隔墙或金属，这对两个方向都有帮助。也可以调高代理的蓝牙发射功率，让秤更容易听到代理。ESP32-C6 默认 +9 dBm，最高 +20 dBm：

```yaml
esp32:
  variant: esp32c6
  framework:
    type: esp-idf
    sdkconfig_options:
      CONFIG_BT_LE_DFT_TX_POWER_LEVEL_P20: y   # +20 dBm；天线增益较高时用 P15 或 P18
```

HA 里显示的信号是代理听到秤的强度，不会因为这个设置而变化。其他 ESP32 芯片的配置项不同。发射功率加天线增益不要超过当地限值（中国和欧盟为 20 dBm EIRP）。

**阿福秤屏幕显示已连接，但 HA 没有数据？**
给蓝牙代理断电重启一次。

**需要几块代理？**
一块就够。每块代理同时能连 3 个蓝牙设备，家里如果还有别的需要连接的蓝牙设备（比如门锁）而不够用，再加一块，HA 会自动选择。
