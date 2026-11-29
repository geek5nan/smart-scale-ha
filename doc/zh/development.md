# 参与开发

[English](../en/development.md) | [简体中文](./development.md) · ← [返回 README](../README_zh.md)

## 快速开始

需要 [uv](https://docs.astral.sh/uv/)。测试会在临时环境里装好 Home Assistant Core 和它的蓝牙依赖，不需要真实的秤、蓝牙或网络：

```bash
git clone https://github.com/geek5nan/smart-scale-ha.git
cd smart-scale-ha
scripts/test.sh                                   # 全部测试
scripts/test.sh tests.test_afu_session            # 一个模块
```

面板用 TypeScript 和 [Lit](https://lit.dev/) 编写，源码在 `frontend/src/`，用 esbuild 打包成 `custom_components/smart_scale/frontend/smart-scale-panel.js`（不提交到仓库）。需要 Node（版本见 `frontend/.node-version`，推荐用 [fnm](https://github.com/Schniz/fnm) 管理）：

```bash
cd frontend
npm ci
npm run build    # 打包一次，几十毫秒
npm run watch    # 改动后自动重新打包
npm run check    # TypeScript 类型检查
```

只改 Python 不需要 Node。

在真实的 Home Assistant 上试：先打包面板，再把 `custom_components/smart_scale` 复制或软链接到测试 Home Assistant 的 `config/custom_components/` 下，然后重启。建议另起一套测试用的 Home Assistant（例如 Docker），用 ESPHome 蓝牙代理通过网络接入，测试机本身不需要蓝牙。一台秤同时只接受一个连接，测试期间请在正式的 Home Assistant 里停用这台秤。

推送和 Pull Request 会在 GitHub Actions 中运行 Python 测试、面板的类型检查和打包、[hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/) 和 HACS 校验。发布 Release 时，工作流会打包面板，把整个集成压成 `smart_scale.zip` 附到 Release 上，HACS 安装的就是这个压缩包。

发布前可从成功的 CI 运行下载 `smart-scale-test-package` 构件，将其中的 `smart_scale.zip` 解压到测试 HA 的 `config/custom_components/smart_scale/`，然后重启测试实例。

## 提交代码

采用 [GitHub flow](https://docs.github.com/zh/get-started/using-github/github-flow)：

1. 从最新的 `main` 拉一个分支，名字说明要做什么，比如 `feat/xxx`、`fix/xxx`、`docs/xxx`。
2. 提交改动并推送这个分支，在 GitHub 上开 Pull Request。
3. CI 全部通过后，用 Create a merge commit 合并进 `main`，分支随即删除。

所有合并都必须生成合并提交，禁止快进（fast-forward）和压缩合并，这样每个 PR 的提交和边界都保留在历史里。本地合并请用 `git merge --no-ff`，或者在仓库里设置 `git config merge.ff false`；同步远端 `main` 用 `git pull --ff-only`（`git config pull.ff only`）。

`main` 始终是可以发布的状态。发版时在 `main` 上创建 Release（标签如 `v0.2.0`），发布工作流会自动打包并附上 `smart_scale.zip`。

## 规范驱动开发

改动秤协议、成员归属、历史记录等对外行为时，先查[能力索引和待办提案](../../openspec/README.md)。每份基线规范都链接到相关验证材料。提案里的增量规范描述目标行为和验收场景。

在仓库根目录运行 `openspec list` 查看已有提案，`openspec status --change <名称>` 查看材料是否齐全。新增行为时，用 `openspec new change <动词-名词>` 建立提案，运行 `openspec instructions proposal --change <动词-名词>` 获取模板。补齐增量规范、设计和任务后，运行 `openspec validate --all --strict --no-interactive`。在功能分支实现并验收，通过后运行 `openspec archive <名称>`，在同一个 PR 审阅合入基线的变化。CI 使用 OpenSpec 2.2.0。

## 架构

```mermaid
flowchart LR
  subgraph brands["registry.py：每种配置条目一个 Brand"]
    afu["scales/afu_fg2508wb"]
    mi["scales/xiaomi_ms3001"]
    hh["household"]
  end
  afu -- 记录 --> store["core/measurements<br/>Home Assistant 决定归属"]
  mi -- 秤自己的记录 --> src["timeline 来源"]
  store --> timeline["core/timeline<br/>所有秤的称重"]
  src --> timeline
  timeline --> matching["core/matching<br/>按体重识别"]
  timeline --> panel["面板、成员实体"]
  store --> bodycomp["core/bodycomp<br/>体成分"]
```

- **品牌（`brand.py`、`registry.py`）**：一种配置条目就是一个 `Brand`：启动函数、实体平台、配置流程、可删除哪些设备、称重来源的名字。集成的公共文件（`__init__.py`、`config_flow.py`、`sensor.py`、`binary_sensor.py`）只读注册表，不认识具体的秤。
- **称重**：没有自己身份名单的秤（如阿福）把每次称重交给 `core/measurements`，由 Home Assistant 决定归属，按体重识别、体成分计算和面板都自动可用。秤自己保存记录、能认人的（如小米）在 `core/timeline` 注册一个来源。面板、成员实体和识别都从 `timeline` 读取所有秤的称重。
- **家庭成员（`household/`、`core/people.py`）**：成员表、成员实体、动作和面板注册。

目录结构：

- `__init__.py`、`config_flow.py`、`sensor.py`、`binary_sensor.py`、`platform.py`：按注册表分派给各品牌。
- `brand.py`、`registry.py`：品牌的定义和清单。
- `i18n.py`、`errors.py`：后端文字和给用户的错误，见“语言与翻译”。
- `diagnostics.py`：配置条目的“下载诊断”。
- `core/`：家庭成员、按体重识别、测量记录、体成分、`timeline`。
- `household/`：家庭成员条目、成员实体、动作、面板注册。
- `scales/afu_fg2508wb/`：蚂蚁阿福 × 沃莱 A1：`protocol.py`（报文解析）、`session.py`（连接与一次称重的流程）、`flow.py`（发现与添加）、`sensor.py`、`binary_sensor.py`。
- `scales/xiaomi_ms3001/`：小米八电极体脂秤：蓝牙协议、报告解析、运动健康同步、认领、上传，以及 `v432/` 体成分模型。
- `vendors/xiaomi/`：小米各款秤共用：账号登录（扫码、密码、短信）与令牌续期、运动健康接口、成员与虚拟成员、读取已绑定设备，以及配置流程里的登录步骤。
- `custom_components/smart_scale/frontend/i18n/`：面板和后端标签的文字；打包出的面板也放在这个目录。
- `frontend/src/`：面板源码，每个文件一个 Lit 组件：
  - `smart-scale-panel.ts`：根组件，读取数据、处理动作，管理弹窗；
  - `context.ts`：交给各组件的 `Ctx`（数据、文字、辅助方法和动作），数据或语言变化时才换新，组件因此只在需要时重绘；
  - `pending-list.ts`、`member-card.ts`、`trend-chart.ts`、`history-list.ts`：待确认、成员卡片、趋势图、称重记录；
  - `details-dialog.ts`、`report.ts`、`member-form.ts`、`picker-dialog.ts`、`confirm-dialog.ts`：弹窗，基于 `widgets.ts` 的 `ModalDialog`（原生 `<dialog>`）；
  - `styles.ts`、`format.ts`、`i18n.ts`、`types.ts`：共享样式、格式化与图标、文字加载、数据类型。

## 实现细节

**阿福秤**
- 有人上秤时秤亮屏并以 iBeacon 广播，HA 随即连接。体重锁定后按体重选人，把资料写给秤，秤约 8 秒后返回两路足对足阻抗。认不出时写入一份极端资料，秤面体脂明显离谱，这次称重进入待确认。
- 识别以每位成员最近一次称重为准（两台秤都算），没有称重时用参考体重。允许误差取 2 kg 和 3% 中较大者；距上次称重超过一周后，每周再放宽 0.5 kg，最多放宽 4 kg。两人都在误差内时留作待确认。
- 每次称重保存体重、两路阻抗和电量。体成分不入库，按归属成员当前的资料用 Segal（1988）公式实时计算，所以改资料或改归属后自动重算；未满 18 岁只给体重和 BMI。
- 阻抗高低频比例异常，或与该成员最近两次以上的读数相差超过 20%，标为异常，只发布体重。约 4 秒内返回全零阻抗，通常是穿袜子或脚没踩到电极。

**小米秤**
- 秤在每份报告里标明它认出的身份（绑定账号本人或该账号下的虚拟成员）。蓝牙报告和运动健康记录用同一套身份，所以不开同步也知道是谁。
- 归属到成员后，按该成员的性别、年龄、身高，用 12 路阻抗以 V432 模型本地计算完整体成分。没有阻抗或超出模型范围（18–99 岁、身高 90–220 cm、体重 20–150 kg）时只给体重和 BMI。
- V432 是为与用户自己的秤互通而独立编写的实现，不含小米、云麦或芯海的代码。按秤内 V432 版本的输出核对：4000 组随机输入中 3367 组的 57 项输出完全一致，其余 633 组两边都拒绝。删除 `v432/` 后集成照常工作，相关称重只显示体重和 BMI。
- 同步首次读取最近 30 天，之后从上次同步前 2 天起读取。同一次称重在两边的时间可能差几分钟，所以按 12 路阻抗和体重去重；只有体重的记录按体重相同、相差 10 分钟以内判断。
- 秤的报告被手机或 HA 通过蓝牙读走后，秤不再自行上传。开启上传后，开启之后测量、7 天以内、已有归属、运动健康里还没有的蓝牙称重会在每次同步后上传，并回读确认，未确认的不会重复提交。上传需要秤的序列号，从秤自行上传过的记录中读取。

## 新增一种秤

以 `scales/afu_fg2508wb/` 为模板：

1. **抓包并写协议**：用 nRF Connect 或 bleak 记录秤的广播和 GATT 交互，在 `protocol.py` 中写成纯函数（输入字节，输出体重、阻抗等），按同样格式用虚构数值生成报文写单元测试（参考 `tests/test_afu_protocol.py`）。
2. **称重流程**：在 `session.py` 中用 Home Assistant 的蓝牙回调发现秤，用 `bleak_retry_connector.establish_connection` 连接，完成一次称重后交给回调。用伪造的客户端按秤发送报文的顺序回放测试，报文用虚构数值生成（参考 `tests/test_afu_session.py`、`tests/afu_frames.py`）。
3. **记录称重**：把 `{"scale": "<品牌>:<地址>", "measured_at", "weight_kg", "person", "impedance", ...}` 交给 `core/measurements`。识别、体成分、面板和成员实体随之可用。秤自己能认人、有自己的记录时，改为在 `core/timeline` 注册来源（参考小米）。
4. **配置流程**：在 `flow.py` 写一个混入类，提供 `async_step_bluetooth`（自动发现）和一个手动添加的步骤。
5. **实体**：秤自己的设备和实体（体重、电量、在线状态等）放在 `sensor.py`、`binary_sensor.py`。
6. **登记品牌**：在包的 `__init__.py` 定义 `BRAND = Brand(...)`，再在 `registry.py` 加一行。
7. **发现规则**：在 `manifest.json` 的 `bluetooth` 中加入广播名或厂商数据的匹配规则，并写匹配测试（参考 `tests/test_afu_discovery_matcher.py`）。
8. **文字**：`strings.json` 和 `translations/*.json` 中加配置步骤、`config.step.user.menu_options.<添加步骤>`、设备名；没有重新配置步骤时加 `config.abort.<model>_no_options`。在 `custom_components/smart_scale/frontend/i18n/*.json` 的 `backend.sources` 和 `backend.titles` 中加来源标签和条目名。`tests/test_registry.py` 会检查这些是否齐全。
9. **文档**：在 `doc/zh/`、`doc/en/` 各加一页，并更新两份 README 的“支持的秤”。

## 语言与翻译

- 代码、注释、日志、内部异常和测试只用英文。`tests/test_registry.py` 会检查翻译文件以外是否出现中文。
- Home Assistant 能翻译的内容放在 `strings.json` 和 `translations/*.json`：配置界面、实体和设备名、动作说明，以及给用户的错误（`exceptions`）。`strings.json` 与 `zh-Hans.json` 内容相同。抛出给用户的错误用 `errors.error("<key>", 名称=值)`。
- 面板文字，以及 Home Assistant 翻译机制管不到的后端文字（条目名、身份标签、来源标签、通知）放在 `custom_components/smart_scale/frontend/i18n/<语言>.json`。面板按用户的界面语言加载，后端用 `i18n.text(hass, "<键>")` 按 Home Assistant 的语言读取。`{0}`、`{1}` 是占位符。
- 加一种语言：复制 `translations/en.json` 和 `custom_components/smart_scale/frontend/i18n/en.json` 并翻译，再在 `i18n.py` 和 `frontend/src/i18n.ts` 中登记。

## 调试

**日志**：在集成页面的 ⋮ 菜单中“启用调试日志”，复现后再关闭即可下载日志；或者写进 `configuration.yaml`：

```yaml
logger:
  default: warning
  logs:
    custom_components.smart_scale: info                          # 每次称重的结果
    custom_components.smart_scale.scales.afu_fg2508wb: debug     # 阿福：连接、报文、锁定、阻抗
    custom_components.smart_scale.scales.xiaomi_ms3001: debug    # 小米：蓝牙读取、同步、认领
    custom_components.smart_scale.vendors.xiaomi: debug          # 小米账号和运动健康接口
```

不重启就想调整级别，可以调用 `logger.set_level` 动作。

**蓝牙**：在“设置 > 设备与服务 > Bluetooth”中查看代理、广播监视器和连接槽。秤上秤后没有出现在广播监视器里，问题在代理或距离；出现了却连不上，通常是另一个蓝牙主机（手机 App、另一套 Home Assistant）占着连接。

**诊断**：配置条目 ⋮ 菜单的“下载诊断”会导出条目设置、设备，以及每个数据来源的称重数量和状态。不含蓝牙密钥、账号、设备 ID、蓝牙地址，也不含成员姓名、体重等读数和称重时间，可以直接附在 Issue 里。

**回放**：把称重流程写成测试回放，比反复上秤快得多。仓库里的报文都是合成的：真实抓包含有体重、阻抗等个人健康数据，只放在本地，不要提交。拿自己的秤核对解码时，把抓到的报文保存在仓库以外的目录，临时写一个脚本或测试读取并对照秤面显示；确认无误后，按 `tests/afu_frames.py` 的方式用虚构的数值生成报文写进测试。

**面板**：一定要在真实的 Home Assistant 页面里验证。Home Assistant 前端会替换表单集合的迭代器，单独打开页面时正常的代码，在 Home Assistant 里可能出错。打包带 source map，浏览器开发者工具里看到的是 TypeScript 源码。面板地址带内容哈希：`npm run watch` 重新打包后，重启 Home Assistant 再刷新页面即可；只换了打包文件、没有重启时，强制刷新页面。
