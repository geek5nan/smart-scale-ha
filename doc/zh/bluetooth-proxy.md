# 蓝牙代理

[English](../en/bluetooth-proxy.md) | [简体中文](./bluetooth-proxy.md) · ← [返回 README](../README_zh.md)

HA 要通过蓝牙连接秤。HA 主机通常离秤太远，或者本身没有蓝牙（比如 NAS、虚拟机），所以需要在秤附近放一个 ESPHome 蓝牙代理：一块 ESP32 开发板，通过 Wi-Fi 把蓝牙转给 HA。

## 准备

- 一块带蓝牙的 ESP32 开发板：ESP32、ESP32-C3、ESP32-S3、ESP32-C6 都可以。ESP32-S2 没有蓝牙，不能用。
- 一根能传数据的 USB 线。
- 一个 USB 充电头，用来长期供电。板子放在离秤 1–3 米的地方。

## 刷机

用官方网页刷机，不需要写任何配置：

1. 用 Chrome 或 Edge 打开 [ESPHome Bluetooth Proxy](https://esphome.io/projects/?type=bluetooth)。
2. 用 USB 连上开发板，选择板子型号（普通开发板选 Generic ESP32、ESP32-C3、ESP32-S3 或 ESP32-C6），点安装。
3. 按提示填写 Wi-Fi。

以后有新版本时，HA 会提示更新固件，点一下就能升级。

<details>
<summary>自己编译（需要 API 加密或自定义设备名时）</summary>

用 HA 的 ESPHome Device Builder 加载项或 ESPHome 命令行新建设备，配置如下（以 ESP32-C6 为例）：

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
```

</details>

## 添加到 HA

板子连上 Wi-Fi 后，打开 设置 > 设备与服务，「已发现」里会出现它，点添加。之后 HA 会自动用它连接附近的蓝牙设备，不需要其他设置。

想确认能用：站到秤上，在 设置 > 设备与服务 > Bluetooth 的广播监视器里应该能看到秤。小米秤的名字是 `Xiaomi 8-Electrode Scale`，阿福秤显示为 `AFU-WL-TZ-A1` 或一串蓝牙地址。信号强于 -85 dBm 比较稳定。

## 常见问题

**秤连不上？**
一台秤同一时间只能连一个设备。关掉手机上的小米运动健康 App；如果另一套 HA 也加了这台秤，先在那边停用。

**阿福秤屏幕显示已连接，但 HA 没有数据？**
给蓝牙代理断电重启一次。

**需要几块代理？**
一块就够。每块代理同时能连 3 个蓝牙设备，家里如果还有别的需要连接的蓝牙设备（比如门锁）而不够用，再加一块，HA 会自动选择。
