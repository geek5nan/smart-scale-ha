# Smart Scale 体脂秤

[English](../README.md) | [简体中文](./README_zh.md)

在 Home Assistant（下称 HA）里直接读取体脂秤：上秤就记录，按家庭成员保存历史，在侧边栏「体脂秤」面板里看趋势和体成分报告。数据通过蓝牙在本地获取，不依赖云端。

> 目前是 Beta 版本，仍在实机验证中。

## 支持的秤

| 秤 | 铭牌型号 | 说明 |
| --- | --- | --- |
| 小米八电极体脂秤 | XMTZC01YM | 八电极，有四肢和躯干的分段数据、心率；可选同步小米运动健康 |
| 蚂蚁阿福 × 沃莱 A1 体脂秤 | FG2508WB | HA 按体重识别是谁，并计算体脂率等指标 |

请以秤底铭牌上的型号为准。名字相近的其他型号暂不支持，例如 2025 年推出的米家八电极体脂秤 S800（MJTZC04YM）、阿福联名的薄荷 B1，欢迎反馈。台湾等地市面上的小米八电极体脂秤多为大陆版，铭牌是 XMTZC01YM 就可以使用。

## 开始使用

1. **准备蓝牙代理**：在秤附近放一块 ESP32 开发板，用网页刷成 ESPHome 蓝牙代理，见[蓝牙代理](./zh/bluetooth-proxy.md)。如果 HA 主机就在秤旁边并且有蓝牙，可以跳过。
2. **安装集成**：见下文。
3. **添加秤**：设置 > 设备与服务 > 添加集成 > Smart Scale，见[小米秤](./zh/xiaomi.md)、[阿福秤](./zh/afu.md)。
4. **添加家庭成员**：在「体脂秤」面板里添加，见[家庭成员与面板](./zh/household.md)。

[![在 Home Assistant 中添加 Smart Scale](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=smart_scale)

## 安装

需要 HA 2026.11 或更新版本。

**HACS（推荐）**

[![在 HACS 中打开 Smart Scale](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=geek5nan&repository=smart-scale-ha&category=integration)

也可以手动添加：HACS > 右上角 ⋮ > 自定义存储库，填入 `https://github.com/geek5nan/smart-scale-ha`，类型选 Integration。然后搜索 Smart Scale 下载，重启 HA。

**手动安装**

从 [Releases](https://github.com/geek5nan/smart-scale-ha/releases) 下载 `smart_scale.zip`，解压到 HA 配置目录下的 `custom_components/smart_scale/`，重启 HA。

> 不要直接复制仓库里的源码：面板需要构建，只有 Release 里的压缩包才包含它。

## 文档

- [蓝牙代理](./zh/bluetooth-proxy.md)
- [小米八电极体脂秤](./zh/xiaomi.md)
- [蚂蚁阿福 × 沃莱 A1 体脂秤](./zh/afu.md)
- [家庭成员与面板](./zh/household.md)
- [参与开发](./zh/development.md)

## 隐私与安全

- 不保存小米账号密码。只有开启「同步小米运动健康」时，才会保存小米的登录凭据，用于自动续期；关闭同步或删除小米条目时会一并清除。
- 小米秤的蓝牙密钥和小米登录凭据以明文保存在 HA 的配置目录里，请妥善保管配置目录和备份。

## 许可证与声明

[MIT](../LICENSE)。本项目与小米、云麦、芯海、蚂蚁集团、沃莱均无关联，不包含任何厂商的代码或二进制文件。
