# 家庭成员与面板

[English](../en/household.md) | [简体中文](./household.md) · ← [返回 README](../README_zh.md)

## 添加家庭成员

在侧边栏「体脂秤」面板右上角点「添加成员」，填写姓名、性别、出生年月、身高，参考体重可选。

- 性别、年龄、身高用来计算体成分。
- 参考体重帮阿福秤在这个人第一次称重前就认出他。
- 用小米秤的话，还要选上「小米八电极秤成员」，见[小米秤](./xiaomi.md#关联家庭成员)。

## 称重归谁

- **小米秤**：秤认出的人已经关联到某个家庭成员，就归给他。
- **阿福秤**：HA 按体重判断。
- 判断不了的，进入面板的「待确认」。

任何一条称重都可以在面板里改给别人，以你指定的为准。

## 面板

- **待确认**：认不出是谁的称重。点名字指定是谁；客人或者秤上放了东西，就点「忽略」，以后还能找回来。
- **成员卡片**：最新数据、和上次相比的变化，以及体重和体脂率的趋势。
- **称重记录**：可以按成员筛选。点名字改成别人，点 ⓘ 查看报告和全部数据。

报告里的参考范围：BMI 按中国成人标准（WS/T 428），四肢骨骼肌指数按 AWGS 2019，其余为常用参考值。仅供参考，不能作为医疗依据。

## 自动化

每个家庭成员都是「👪 家庭成员」下的一个设备，设备页上的「访问」会打开面板。

在成员的设备页点「添加至… > 自动化」，触发条件选「称重」，就能做「称完体重发通知」这类自动化。也可以用 `smart_scale_weighing` 事件触发，事件里有成员、体重、体脂等各项指标，以及是哪台秤测的：

```yaml
triggers:
  - trigger: event
    event_type: smart_scale_weighing
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.event.data.name }} {{ trigger.event.data.weight_kg }} kg"
```

一次称重归到某人名下时触发一次，包括新称的、从小米运动健康补回的，以及在面板里改给别人的。

## 动作

| 动作 | 用途 |
| --- | --- |
| `smart_scale.list_measurements` | 列出称重记录 |
| `smart_scale.get_measurement` | 查看一次称重的全部数据 |
| `smart_scale.assign_measurement` | 指定或更改一次称重归谁 |
| `smart_scale.ignore_measurement` | 忽略或恢复一条待确认的称重 |
| `smart_scale.add_member` / `update_member` / `remove_member` | 管理家庭成员（需管理员） |
| `smart_scale.sync_mi_fitness` | 立即从小米运动健康同步 |
| `smart_scale.upload_weighing` | 把一次称重上传到小米运动健康（需管理员） |
