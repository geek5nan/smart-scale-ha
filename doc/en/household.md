# Household members and the panel

[English](./household.md) | [简体中文](../zh/household.md) · ← [Back to README](../../README.md)

## Adding household members

In the “Body scale” sidebar panel, click “Add member” (top right) and enter a name, sex, birth year and month, height, and optionally a reference weight.

- Sex, age and height are used for body composition.
- The reference weight lets the AFU scale recognise the person before their first weighing.
- With the Xiaomi scale, also pick their “Xiaomi 8-electrode scale member”; see [Xiaomi scale](./xiaomi.md#linking-household-members).

In the Body scale panel under **Settings → Weighing data and member import**, choose **Read Mi Fitness members once** to keep a local directory with Bluetooth-only operation. Repeat to refresh it. Under **Household members**, select **Add or link from Mi Fitness**. Choose the account owner or a virtual member to review a new profile or link an existing local member. Linking preserves that member’s profile and history. When cloud sync is enabled, opening the directory fetches the current list.

## Who a weighing belongs to

- **Xiaomi scale**: whoever the scale recognised, if they are linked to a household member.
- **AFU scale**: HA decides by weight.
- Anything that can't be decided goes to “Pending” in the panel.

You can give any weighing to someone else in the panel; your choice always wins.

## The panel

- **Pending**: weighings nobody could be matched to. Click a name to assign one; for a guest, or something left on the scale, click Ignore. Ignored weighings can be brought back later.
- **Member cards**: the latest figures, the change since last time, and weight and body fat trends.
- **History**: filter by member. Click a name to give a weighing to someone else, or ⓘ to see the report and every value.

Reference ranges in reports: BMI follows the Chinese adult standard (WS/T 428), appendicular skeletal muscle index follows AWGS 2019, the rest are common reference values. For reference only, not medical advice.

## Automations

Each household member is a device under “👪 Household”; Visit on the device page opens the panel.

On a member's device page, choose “Add to… > Automation” and pick the “Weighed” trigger to, say, get a notification after weighing. You can also trigger on the `smart_scale_weighing` event, which carries the member, weight, body fat and other figures, and which scale measured it:

```yaml
triggers:
  - trigger: event
    event_type: smart_scale_weighing
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.event.data.name }} {{ trigger.event.data.weight_kg }} kg"
```

It fires once whenever a weighing is given to someone: a new one, one filled in from Mi Fitness, or one reassigned in the panel.

## Actions

| Action | Purpose |
| --- | --- |
| `smart_scale.list_measurements` | List weighings |
| `smart_scale.get_measurement` | Every value of one weighing |
| `smart_scale.assign_measurement` | Assign a weighing, or give it to someone else |
| `smart_scale.ignore_measurement` | Ignore or restore a pending weighing |
| `smart_scale.add_member` / `update_member` / `remove_member` | Manage household members (admin) |
| `smart_scale.sync_mi_fitness` | Sync with Mi Fitness now |
| `smart_scale.upload_weighing` | Upload a weighing to Mi Fitness (admin) |
