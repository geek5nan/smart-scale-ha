# AFU × Welland A1 body scale

[English](./afu.md) | [简体中文](../zh/afu.md) · ← [Back to README](../../README.md)

## Adding it

The AFU scale stays silent until someone steps on it. Stand on the scale and it shows up under Discovered in Settings > Devices & services; click Add.

You can also add it by hand: Settings > Devices & services > Add integration > Smart Scale > AFU × Welland A1 body scale, and submit while standing on the scale.

Several AFU scales share one entry. To remove a scale, delete its device.

## How it knows who you are

The AFU scale doesn't know anyone; HA decides by weight: whoever's latest weighing is closest (or their reference weight before their first weighing). HA then sends that person's height, age and sex to the scale, which is what lets the scale measure and show body fat.

If HA can't tell (two people of similar weight, for example), the scale shows an obviously wrong body fat and the weighing goes to “Pending” in the panel. Pick the person there and body composition is recalculated for them.

## Entities

Weight, battery, signal strength and online state.

## FAQ

**The scale shows an absurd body fat?**
HA didn't recognise you. Pick the right person under “Pending” in the panel.

**It says “Impedance suspicious”?**
Usually socks, or not standing properly. Step on barefoot and weigh again. Only the weight is kept this time.

**Body fat differs from the Xiaomi scale?**
The AFU scale measures only between the feet, so its body fat is an estimate; the Xiaomi scale has eight electrodes. A point or two of difference is normal.
