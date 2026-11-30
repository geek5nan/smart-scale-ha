"""Optional Mi Fitness member reconciliation for the local MS3001 measurement."""
import asyncio
from datetime import timedelta
import logging
import time

import aiohttp
import voluptuous as vol

from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt

from ...core.entry_actions import register
from .instance import suffix
from ...vendors.xiaomi.members import create_member, create_profile, rename_member, remove_member, virtual
from . import cloud_sync
from .composition import calculate
from .binding import device_id
from .claims import claim, selected_member, upload as upload_weighing
from .history import DOMAIN as HISTORY
from .config import CLOUD_STATUS, UPLOAD, UPLOAD_SINCE, settings
from ...vendors.xiaomi.fitness import MutationRejected, SessionExpired, member_directory, pending_rows
from ...vendors.xiaomi.session import FitnessClient, load_session
from ...const import DOMAIN as SERVICES
from ...errors import error

# Internal key for hass.data, dispatcher signals and Store file names; the
# actions and events use the integration domain.
DOMAIN = "ms3001_reconcile"
SYNC_INTERVAL = timedelta(minutes=30)


async def setup(hass, entry, ingest=None):
    config = settings(entry)
    did = device_id(config)
    scope = suffix(entry)
    session = await load_session(hass, scope)
    if not session:
        raise ConfigEntryAuthFailed("Sign in to Mi Fitness")
    store = Store(hass, 1, DOMAIN + ".results" + scope, private=True, atomic_writes=True)
    saved = await store.async_load() or {"by_time": {}, "latest": {}}
    hass.data[DOMAIN + scope] = saved
    lock = asyncio.Lock()
    journal = Store(hass, 1, DOMAIN + ".claims" + scope, private=True, atomic_writes=True)
    # Kept apart from claim receipts: those are replayed into the archive as Mi Fitness records,
    # while an upload's weighing is already there as a Bluetooth report.
    upload_journal = Store(hass, 1, DOMAIN + ".uploads" + scope, private=True, atomic_writes=True)
    uploading = bool(config.get(UPLOAD))

    receipts = await journal.async_load() or {}
    completed = hass.data["ms3001_completed_claims" + scope] = {k:r for k,r in receipts.items() if r.get("stage") == "done"}

    # What the panel shows about the cloud side; kept in memory only, rebuilt on every setup.
    status = hass.data[CLOUD_STATUS + scope] = {"account": str(session.get("uid", ""))[-4:] or None, "last_sync": None, "error": None}
    client = FitnessClient(hass, session, lambda: entry.async_start_reauth(hass), scope)
    fetch = client.fetch

    async def device_serial():
        """The scale's serial number, which a claim upload must carry. Records the scale uploaded
        itself (over Wi-Fi) have it; those the app uploaded carry "0"."""
        if saved.get("device_serial"):
            return saved["device_serial"]
        cursor = int(time.time() * 1000)
        for _ in range(cloud_sync.MAX_PAGES):
            page = await fetch("pull", {"uid": int(session["uid"]), "did": did, "pageSize": cloud_sync.PAGE_SIZE, "createTime": cursor})
            if (serial := cloud_sync.device_serial(page, did)):
                saved["device_serial"] = serial
                await store.async_save(saved)
                return serial
            if len(page) < cloud_sync.PAGE_SIZE:
                break
            cursor = min(r["createTime"] for r in page)
        raise ValueError("The scale serial is not known yet: the scale must upload a weighing by itself at least once, with no phone or Home Assistant connected")

    async def read_members():
        return await fetch("account/list", {"uid": int(session["uid"]), "did": did})

    async def refresh_members(rows=None):
        if rows is None:
            rows = await read_members()
        # A sign-in saved while fetching the binding has no imported mapping yet.
        directory = member_directory(rows, session.get("members", []), session["uid"])
        if directory != saved.get("directory"):
            names = {p["id"]: p["name"] for p in directory}
            def renamed(result):
                person = result.get("person_id")
                return {**result, "member": names[person]} if person in names else result
            updated = {**saved, "directory": directory, "latest": renamed(saved["latest"]),
                       "by_time": {k: renamed(v) for k, v in saved["by_time"].items()}}
            await store.async_save(updated)
            saved.update(updated)
            hass.bus.async_fire(SERVICES + "_members_changed", {"members": choices(directory)})
            async_dispatcher_send(hass, DOMAIN + "_directory" + scope)
            async_dispatcher_send(hass, DOMAIN + "_updated" + scope)
        return directory

    def choices(directory):
        people = []
        for p in directory:
            name = p["name"]
            if sum(other["name"] == name for other in directory) > 1:
                name += "（" + p["account_ids"][0] + "）"
            people.append({"id": p["id"], "name": name})
        return people

    async def virtual_members(call):
        async with lock:
            rows = await read_members()
            directory = await refresh_members(rows)
            accounts = {str(r["accountId"]) for r in virtual(rows, session["uid"])}
            return {"members": [dict(option, current_name=p["name"]) for p, option in zip(directory, choices(directory))
                                if p["account_ids"][0] in accounts]}

    async def save_virtual_member(call):
        user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
        if not user or not user.is_admin:
            raise error("admin_required")
        name = call.data.get("name", "").strip()
        if call.service != "remove_virtual_member" and not name:
            raise error("name_required")
        async with lock:
            try:
                if call.service in ("rename_virtual_member", "remove_virtual_member"):
                    directory = await refresh_members()
                    _, account = selected_member(directory, call.data["person_id"])
                    if call.service == "remove_virtual_member":
                        rows, _ = await remove_member(fetch, read_members, session["uid"], account, call.data["expected_name"])
                        await refresh_members(rows)
                        return {"verified": True, "removed": True}
                    rows, account = await rename_member(fetch, read_members, session["uid"], account,
                                                        call.data["expected_name"], name)
                else:
                    receipts = Store(hass, 1, DOMAIN + ".member_creations" + scope, private=True, atomic_writes=True)
                    rows, account = await create_member(fetch, read_members, session["uid"],
                        create_profile(call.data, hass.config.time_zone), await receipts.async_load() or {}, receipts.async_save)
                directory = await refresh_members(rows)
                member = next(p for p in directory if p["account_ids"] == [account])
                return {"verified": True, "person_id": member["id"], "name": member["name"]}
            except (ValueError, KeyError) as exc:
                raise error("xiaomi_failed", error=exc) from exc
            except (aiohttp.ClientError, TimeoutError) as exc:
                raise error("xiaomi_interrupted") from exc

    async def list_claims(call):
        try:
            async with lock:
                directory = await refresh_members()
            rows = await pending_rows(fetch, did)
            people = choices(directory)
            receipts = await journal.async_load() or {}
            queued = {str(r["id"]) for r in rows}
            unfinished = []
            for stamp, receipt in receipts.items():
                if receipt["stage"] == "done" or receipt["claim_id"] in queued:
                    continue
                member = next((p for p in directory if receipt["account"] in
                               [str(a) for a in p.get("account_ids", [])]), None)
                if member:
                    unfinished.append({"id": receipt["claim_id"], "measured_ms": int(stamp),
                                       "weight": receipt["weight"], "person_id": member["id"]})
            return {"unfinished":unfinished, "rows":[{"id":str(r["id"]), "measured_ms":r["createTime"], "weight":r["weight"]} for r in rows],
                    "members":people}
        except (ValueError, KeyError, aiohttp.ClientError, TimeoutError) as exc:
            raise error("mi_fitness_read_failed") from exc

    async def claim_member(call):
        user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
        if not user or not user.is_admin:
            raise error("admin_required")
        async with lock:
            stamp = call.data["measured_ms"]
            key = str(stamp)
            records = hass.data.get("ms3001_history" + scope, {}).get("archive", {}).get("records", {})
            local = records.get(key, {})
            pages = await journal.async_load() or {}
            async def persist(value):
                pages[key] = value
                await journal.async_save(pages)
            try:
                serial = await device_serial()
                rows = await read_members()
                person, account = selected_member(await refresh_members(rows), call.data["person_id"])
                profile = next(r for r in rows if str(r.get("accountId")) == account)
                row = local.get("row", {})
                if row and (row["weight"] != call.data["weight"] or row["person"] not in ("unassigned", person["id"])):
                    raise ValueError("The chosen member or weight conflicts with an existing Home Assistant record")
                result = await claim(fetch, session["uid"], person, account, stamp, call.data["claim_id"],
                                     call.data["weight"], serial, pages.get(key), persist,
                                     device_id=did, calculate=lambda source: calculate(hass, profile, source))
            except ValueError as exc:
                raise error("xiaomi_failed", error=exc) from exc
            except (aiohttp.ClientError, TimeoutError) as exc:
                raise error("mi_fitness_no_result") from exc
            completed[key] = pages[key]
            async_dispatcher_send(hass, "ms3001_claims_updated" + scope)
            return result

    async_dispatcher_send(hass, DOMAIN + "_directory" + scope)
    register(hass, entry, "list_virtual_members", virtual_members, schema=vol.Schema({}),
                                 supports_response=SupportsResponse.ONLY)
    register(hass, entry, "add_virtual_member", save_virtual_member, schema=vol.Schema({
        vol.Required("name"): str, vol.Required("sex"): vol.In([1, 2]), vol.Required("birthday"): str,
        vol.Required("height"): int, vol.Required("target_kg"): vol.Coerce(float),
    }), supports_response=SupportsResponse.ONLY)
    register(hass, entry, "remove_virtual_member", save_virtual_member, schema=vol.Schema({
        vol.Required("person_id"): str, vol.Required("expected_name"): str,
    }), supports_response=SupportsResponse.ONLY)
    register(hass, entry, "rename_virtual_member", save_virtual_member, schema=vol.Schema({
        vol.Required("name"): str, vol.Required("person_id"): str, vol.Required("expected_name"): str,
    }), supports_response=SupportsResponse.ONLY)
    register(hass, entry, "list_claims", list_claims, schema=vol.Schema({}),
                                 supports_response=SupportsResponse.ONLY)
    register(hass, entry, "claim_member", claim_member, schema=vol.Schema({
        vol.Required("measured_ms"): int, vol.Required("claim_id"): str,
        vol.Required("person_id"): str, vol.Required("weight"): vol.Coerce(float),
    }), supports_response=SupportsResponse.ONLY)

    async def initial_members():
        """Read the member list once after start, so household members can be linked to it.
        Reading only; until now it was fetched only when a check or claim ran."""
        try:
            async with lock:
                await refresh_members()
        except (SessionExpired, ValueError, KeyError, aiohttp.ClientError, TimeoutError) as exc:
            logging.getLogger(__name__).warning("Reading the Mi Fitness member list failed (%s); refresh the panel later", type(exc).__name__)

    async def sync(now_ms=None):
        """Merge recent Mi Fitness records, so weighings the phone app took reach Home Assistant."""
        now_ms = now_ms or int(time.time() * 1000)
        day = 86_400_000
        last = saved.get("cloud_synced_ms")
        since = last - cloud_sync.OVERLAP_DAYS * day if last else now_ms - cloud_sync.SYNC_DAYS * day
        async with lock:
            rows = await cloud_sync.read(fetch, session["uid"], did, since, now_ms)
            # Every weighing still waiting in Mi Fitness, however old: it stays pending until assigned.
            pending = [{**r, "_pending": True} for r in await pending_rows(fetch, did)]
        changed = await ingest(cloud=rows + pending) if ingest else 0
        if (serial := cloud_sync.device_serial(rows, did)):
            saved["device_serial"] = serial
        saved["cloud_synced_ms"] = max([r["createTime"] for r in rows] + [last or since])
        await store.async_save(saved)
        uploaded = await upload_identified(now_ms) if uploading and ingest else 0
        return {"records": len(rows), "pending": len(pending), "changed": changed or 0, "uploaded": uploaded}

    async def upload_one(key, observation, account):
        """Upload one Bluetooth weighing as the Mi Fitness member with this account, then mark it."""
        directory = saved.get("directory") or await refresh_members()
        person = next((p for p in directory if account in map(str, p.get("account_ids", []))), None)
        if person is None:
            raise ValueError("This member is not in the Mi Fitness member list")
        pages = await upload_journal.async_load() or {}

        async def persist(value):
            pages[key] = value
            await upload_journal.async_save(pages)
        serial = await device_serial()
        rows = await read_members()
        profile = next(r for r in rows if str(r.get("accountId")) == account)
        report = await upload_weighing(
            fetch, session["uid"], person, account, cloud_sync.upload_source(key, observation), serial,
            pages.get(key), persist, calculate=lambda source: calculate(hass, profile, source), device_id=did)

        def mark(archive):
            ble = archive.get("bluetooth", {}).get(key)
            if ble is None:
                return False
            ble["uploaded"] = {"uid": str(session["uid"]), "account": account}
            ble["cloud_id"] = report.get("id")
            return True
        await ingest(update=mark)

    async def upload_identified(now_ms):
        """Weighings the scale attributed to a member of this account, read over Bluetooth only."""
        archive = hass.data.get(HISTORY + scope, {}).get("archive", {})
        since = max(config.get(UPLOAD_SINCE) or now_ms, now_ms - cloud_sync.UPLOAD_DAYS * 86_400_000)
        done = 0
        for key, observation in cloud_sync.upload_candidates(archive, since)[:5]:
            decoded = observation.get("decoded") or {}
            owner, virtual = str(decoded.get("owner_uid") or ""), decoded.get("virtual_id")
            if not owner or owner != str(session["uid"]) or virtual is None:
                continue  # nobody identified, or another account's member: left for the panel
            account = owner if str(virtual) in ("0", owner) else str(virtual)
            try:
                async with lock:
                    await upload_one(key, observation, account)
                done += 1
            except (ValueError, KeyError, StopIteration, MutationRejected, aiohttp.ClientError, TimeoutError) as exc:
                logging.getLogger(__name__).warning("Uploading an MS3001 weighing to Mi Fitness failed (%s)", exc)
        if done:
            logging.getLogger(__name__).info("Uploaded %s MS3001 weighings to Mi Fitness", done)
        return done

    async def upload_now(call):
        """Upload one Bluetooth weighing as the chosen Mi Fitness member (the panel's assignment)."""
        user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
        if not user or not user.is_admin:
            raise error("admin_required")
        key = str(call.data["measured_ms"])
        observation = hass.data.get(HISTORY + scope, {}).get("archive", {}).get("bluetooth", {}).get(key)
        if observation is None or observation.get("cloud_id"):
            raise error("upload_not_eligible")
        directory = saved.get("directory") or await refresh_members()
        person = next((p for p in directory if p["id"] == call.data["person_id"]), None)
        if person is None or len(person.get("account_ids", [])) != 1:
            raise error("unknown_mi_member")
        try:
            async with lock:
                await upload_one(key, observation, str(person["account_ids"][0]))
        except (ValueError, KeyError, StopIteration, MutationRejected) as exc:
            raise error("xiaomi_failed", error=str(exc) or "upload failed") from exc
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise error("upload_no_result") from exc
        return {"uploaded": True}

    if uploading:
        register(hass, entry, "upload_weighing", upload_now, schema=vol.Schema({
            vol.Required("measured_ms"): int, vol.Required("person_id"): str,
        }), supports_response=SupportsResponse.OPTIONAL)

    async def sync_recorded():
        try:
            result = await sync()
        except Exception as exc:
            status["error"] = type(exc).__name__
            raise
        status.update(last_sync=dt.utcnow().isoformat(), error=None)
        return result

    async def sync_quietly(*_):
        try:
            result = await sync_recorded()
            if result["changed"]:
                logging.getLogger(__name__).info("Filled in %s MS3001 weighings from Mi Fitness", result["changed"])
        except (HomeAssistantError, SessionExpired, ValueError, KeyError, aiohttp.ClientError, TimeoutError) as exc:
            logging.getLogger(__name__).warning("Syncing MS3001 weighings from Mi Fitness failed (%s)", type(exc).__name__)

    async def sync_now(call):
        try:
            return await sync_recorded()
        except (SessionExpired, ValueError, KeyError, aiohttp.ClientError, TimeoutError) as exc:
            raise error("sync_failed") from exc

    register(hass, entry, "sync_mi_fitness", sync_now, schema=vol.Schema({}),
                                 supports_response=SupportsResponse.OPTIONAL)

    async def start():
        await initial_members()
        await sync_quietly()

    entry.async_create_background_task(hass, start(), "MS3001 Mi Fitness members and records")
    entry.async_on_unload(async_track_time_interval(hass, sync_quietly, SYNC_INTERVAL))


def unload(hass, scope=""):
    hass.data.pop("ms3001_completed_claims" + scope, None)
    hass.data.pop(CLOUD_STATUS + scope, None)
    hass.data.pop(DOMAIN + scope, None)
