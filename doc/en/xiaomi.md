# Xiaomi 8-Electrode Body Composition Scale

[English](./xiaomi.md) | [简体中文](../zh/xiaomi.md) · ← [Back to README](../../README.md)

## Adding it

The Xiaomi scale encrypts its Bluetooth data, so HA needs the scale's Bluetooth key. The key belongs to the Xiaomi account the scale is bound to; signing in once while adding the scale fetches it for you.

1. Settings > Devices & services > Add integration > Smart Scale > Xiaomi 8-Electrode Body Composition Scale.
2. Choose “Sign in to that Xiaomi account to get the key”. Scan with WeChat or Xiaomi Home and confirm the account that owns the scale. Return to Home Assistant; if WeChat opens the Xiaomi Account Center, you can close that page. Account and password sign-in is also available.
3. Choose where data comes from:
   - **Read over Bluetooth**: readings arrive a few seconds after you step on, without the cloud. Recommended.
   - **Sync with Mi Fitness**: optional; see [below](#mi-fitness-optional).
   - **Upload to Mi Fitness**: optional, off by default.
4. **Before your first Bluetooth weighing in HA, fully close Mi Fitness on your phone.** The app can keep the scale connected in the background after you return to the home screen. On iPhone, swipe Mi Fitness up in the app switcher. On Android, use Force stop in App info. Then step on barefoot, hold the handle until the scale displays body fat, and check the Body scale panel in HA.

If you already have the key, choose “Enter the key yourself” in step 2. With only Bluetooth on, the sign-in is used just to get the key and is not kept.

Add each scale separately. Under Settings → Accounts you can check the saved sign-in or sign out for a particular scale.

## Linking household members

The Xiaomi scale recognises who is weighing by itself, among the members in Mi Fitness: the account owner and any family members added in the app.

In the “Body scale” panel, edit a household member and pick them under “Xiaomi 8-electrode scale member”. From then on their weighings are filed under them automatically.

Can't find the person in the list? Without Mi Fitness sync, the list only shows people who have already weighed on the scale, with names like “Xiaomi account owner (ending 1234)”. Have them weigh once, then come back.

## Mi Fitness (optional)

Everything works without it: Bluetooth reading, recognising members and body composition all happen locally. Turning it on adds:

- Weighings HA missed (while the phone app was connected, for example) are filled in every 30 minutes, or on demand with `smart_scale.sync_mi_fitness`.
- Member names from Mi Fitness when linking household members.
- When you assign a weighing in HA, it is claimed in Mi Fitness too. If that fails you get a notification; HA keeps your choice either way.

With “Upload to Mi Fitness” also on, weighings HA received over Bluetooth that the app doesn't have are uploaded, so the app stays complete. Only weighings taken after you turn it on are uploaded.

## Changing the configuration

Settings > Devices & services > Smart Scale > ⋮ on the “Xiaomi” entry > Reconfigure. Choose Weighing data and member import for everyday settings. Under Update this scale’s Bluetooth key, retrieve it from the account or enter it manually. To add another device, use Add entry on the integration page.

## Entities

- `sensor.ms3001_weight`: the latest weighing
- `binary_sensor.ms3001_connected`: Bluetooth reading status
- `sensor.ms3001_last_seen`, `sensor.ms3001_signal_strength`: diagnostics; the latter is disabled by default

## FAQ

**I weighed, but HA got nothing?**
If the scale displays a result but HA history is empty, Mi Fitness may still be connected in the background. Fully close it and try another weighing. If Mi Fitness sync is on and the missed report reached Xiaomi’s cloud, a later sync can fill it in.

**Is HA's body fat the same as the app's?**
Yes. HA uses the same model as the scale and the app, with the sex, age and height you entered in HA. If those differ from the app, so will the results.

**Upload is on, but nothing is uploaded?**
Uploading needs the scale's serial number, which HA reads from a weighing the scale uploaded by itself. Let the scale upload once with neither the phone app nor HA connected.
