"""The MS3001's measurement archive: Bluetooth reports, Mi Fitness records and claim receipts."""
import asyncio
from copy import deepcopy

from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.storage import Store

from .instance import suffix
from .binding import device_id
from .config import settings
from .model import merge_receipt, update_profiles

DOMAIN = "ms3001_history"


async def setup(hass, entry, *, owner_uid=None):
    scope = suffix(entry)
    store = Store(hass, 1, DOMAIN + ".archive" + scope, private=True, atomic_writes=True)
    data = await store.async_load() or {"profiles": {}, "records": {}}
    # owner_uid: the Xiaomi account the scale is bound to, for telling its members apart.
    runtime = hass.data[DOMAIN + scope] = {"archive": data, "owner_uid": owner_uid}
    cached_directory = []
    if owner_uid:
        result_store = Store(hass, 1, "ms3001_reconcile.results" + scope, private=True, atomic_writes=True)
        cached_directory = (await result_store.async_load() or {}).get("directory", [])
    lock = asyncio.Lock()

    async def ingest(replay=False, ble=None, cloud=None, update=None):
        """Merge new observations into the archive; returns how many Mi Fitness records changed."""
        async with lock:
            updated = deepcopy(runtime["archive"])
            changed, synced = (bool(update(updated)) if update else False), 0
            if ble is not None:
                from .ble_history import save_event
                changed = save_event(updated, ble, hass.config.time_zone) or changed
            directory = hass.data.get("ms3001_reconcile" + scope, {}).get("directory", [])
            if replay:
                for key, receipt in hass.data.get("ms3001_completed_claims" + scope, {}).items():
                    changed = merge_receipt(updated, key, receipt, directory, hass.config.time_zone, device_id=device_id(settings(entry))) or changed
            if cloud:
                from .cloud_sync import merge
                synced = merge(updated, cloud, directory, hass.config.time_zone)
                changed = changed or bool(synced)
            changed = update_profiles(updated, directory) or changed
            if updated.get("bluetooth"):
                from .cloud_sync import correlate
                changed = correlate(updated) or changed
            if updated.get("bluetooth"):
                from .ble_history import assign_reports
                ble_directory = hass.data.get("ms3001_reconcile" + scope, {}).get("directory", cached_directory)
                changed = assign_reports(updated, owner_uid, ble_directory) or changed
            if not changed:
                return synced
            await store.async_save(updated)
            runtime.update(archive=updated)
            async_dispatcher_send(hass, DOMAIN + scope)
            return synced

    async def replay_claims():
        await ingest(replay=True)

    entry.async_on_unload(async_dispatcher_connect(hass, "ms3001_reconcile_directory" + scope, replay_claims))
    entry.async_on_unload(async_dispatcher_connect(hass, "ms3001_claims_updated" + scope, replay_claims))
    await ingest(replay=True)
    return ingest
