"""The household entry: members as devices, their entities, the weighing actions and the panel."""
import hashlib
import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.core import SupportsResponse, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.service import async_register_admin_service

from .. import i18n
from ..const import DOMAIN, EVENT_WEIGHING, MODEL_HOUSEHOLD, model
from ..errors import error
from ..core import bodycomp, measurements as measurements_mod, people as people_mod, timeline

_LOGGER = logging.getLogger(__name__)
PANEL_PATH = "smart-scale"
STATIC_URL = "/smart_scale_static"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
SERVICES = ("list_measurements", "get_measurement", "assign_measurement", "ignore_measurement", "dismiss_identity", "add_member", "update_member", "remove_member", "link_member_identity", "import_members")
MEMBER_FIELDS = {
    vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1)),
    vol.Required("sex"): vol.In(["male", "female"]),
    vol.Required("birth_year"): vol.Coerce(int),
    vol.Optional("birth_month"): vol.Any(None, vol.Coerce(int)),
    vol.Required("height_cm"): vol.Coerce(float),
    vol.Optional("reference_weight_kg"): vol.Any(None, vol.Coerce(float)),
    vol.Optional("identity_links"): {vol.All(str, vol.Match(r"^[a-z][a-z0-9_]*$")): vol.Any(None, vol.All(str, vol.Strip, vol.Length(min=1)))},
    vol.Optional("ms3001_person"): vol.Any(None, str),
}


async def async_setup_entry(hass, entry):
    people = await people_mod.async_get(hass)
    store = await measurements_mod.async_get(hass)
    # Weighings of a removed member go back to pending; their device goes.
    owners = {r.get("person") for r in store.records} | set(store.assignments.values())
    for person_id in owners - set(people.people) - {None}:
        await store.async_forget_person(person_id)
    sync_member_devices(hass, entry, people)
    entry.async_on_unload(timeline.register(hass, "store", store.weighings))
    announcer = Announcer(hass, entry, people)
    register_services(hass, people, store, announcer)
    register_member_services(hass, entry, people)
    await register_panel(hass, entry)
    entry.async_on_unload(lambda: unregister_services(hass))


def panel_version() -> str | None:
    """Content hash of the panel and its text, so browsers fetch them again whenever they change."""
    bundle = FRONTEND / "smart-scale-panel.js"
    if not bundle.is_file():
        return None
    files = [bundle, *sorted((FRONTEND / "i18n").glob("*.json"))]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]


async def register_panel(hass, entry):
    """A sidebar "Body scale" panel served from this integration; skipped where the frontend is not loaded."""
    if "frontend" not in hass.config.components:
        return
    from homeassistant.components import frontend, panel_custom
    from homeassistant.components.http import StaticPathConfig

    data = hass.data.setdefault(DOMAIN, {})
    if not data.get("static_registered"):
        await hass.http.async_register_static_paths([StaticPathConfig(STATIC_URL, str(FRONTEND), False)])
        data["static_registered"] = True
    version = await hass.async_add_executor_job(panel_version)
    if version is None:
        # The panel is built from frontend/ in the repository and shipped in release archives.
        _LOGGER.error("The Smart Scale panel is missing; install a release, or run npm run build in frontend/")
        return
    await panel_custom.async_register_panel(
        hass, frontend_url_path=PANEL_PATH, webcomponent_name="smart-scale-panel",
        module_url=f"{STATIC_URL}/smart-scale-panel.js?v={version}",
        sidebar_title=i18n.text(hass, "sidebar_title"), sidebar_icon="mdi:scale-bathroom", require_admin=False)
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False))


def _status_entities(entities, device_id) -> dict:
    """The entities the panel reads a scale's state from: connected, last seen and battery, when it has them."""
    status = {}
    for ent in er.async_entries_for_device(entities, device_id):
        if ent.disabled:
            continue
        kind = ent.device_class or ent.original_device_class
        if ent.domain == "binary_sensor" and kind == "connectivity":
            status.setdefault("connected", ent.entity_id)
        elif ent.domain == "sensor" and kind == "battery":
            status.setdefault("battery", ent.entity_id)
        elif ent.domain == "sensor" and kind == "timestamp":
            status.setdefault("last_seen", ent.entity_id)
    return status


def scale_devices(hass):
    """Every scale with what the panel's settings need: its entry, whether that entry can be
    reconfigured, and the entities that show its state. Sleeping scales included, household profiles not."""
    from ..registry import brand_of  # the registry imports this package's brand
    registry, entities = dr.async_get(hass), er.async_get(hass)
    devices = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if model(entry) == MODEL_HOUSEHOLD:
            continue
        brand = brand_of(entry)
        reconfigurable = bool(brand.reconfigure_step)
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
            keys = {key for domain, key in device.identifiers if domain == DOMAIN}
            removal = brand.panel_removal(entry, keys) if brand.panel_removal else None
            devices[device.id] = {"id": device.id, "name": device.name_by_user or device.name or entry.title,
                                  "model": device.model or "", "entry_id": entry.entry_id,
                                  "removal": removal, "reconfigurable": reconfigurable, "status": _status_entities(entities, device.id)}
    return sorted(devices.values(), key=lambda item: (item["name"].casefold(), item["id"]))


def register_services(hass, people, store, announcer):
    def marked(weighing):
        return {**weighing, "ignored": weighing["pending"] and weighing["id"] in store.ignored}

    def find(weighing_id):
        return next((marked(w) for w in timeline.weighings(hass, people) if w["id"] == weighing_id), None)

    async def list_measurements(call):
        rows = [marked(w) for w in timeline.weighings(hass, people) if call.data.get("person_id") in (None, w["person"])]
        if call.data.get("pending_only"):
            rows = [w for w in rows if w["pending"] and not w["ignored"]]
        sources = {name: source.info() for name, source in timeline.sources(hass).items() if source.info}
        return {"measurements": rows[-call.data["limit"]:],
                "dismissed_identities": sorted(store.dismissed_identities),
                "people": people.choices(),
                "members": {pid: dict(p) for pid, p in people.people.items()},
                "sources": sources, "scales": scale_devices(hass)}

    async def assign_measurement(call):
        weighing_id = call.data["measurement_id"]
        person_id = call.data.get("person_id") or None
        member = people.get(person_id)
        if person_id and member is None:
            raise error("unknown_member")
        announcer.expect(weighing_id)
        try:
            if (source := timeline.source_of(hass, weighing_id)) is not None:
                # A scale whose records live elsewhere (the MS3001's archive) assigns through itself.
                if source.assign is None:
                    raise error("not_reassignable")
                await source.assign(hass, call, weighing_id, person_id, member)
            else:
                record = store.get(weighing_id)
                if record is None:
                    raise error("weighing_not_found")
                if record.get("impedance"):
                    recent = store.recent_lows(person_id, record["scale"], exclude=record["id"]) if person_id else []
                    record["quality"] = bodycomp.impedance_quality(*record["impedance"][:2], recent)
                await store.async_assign(record["id"], person_id)
        except Exception:
            announcer.explicit.discard(weighing_id)
            raise
        if person_id:
            await store.async_ignore(weighing_id, False)
        async_dispatcher_send(hass, timeline.SIGNAL)
        return {"measurement": find(weighing_id)}

    async def get_measurement(call):
        """One weighing with everything its scale reported, for the panel's details view."""
        weighing = find(call.data["measurement_id"])
        if weighing is None:
            raise error("weighing_not_found")
        source = timeline.source_of(hass, weighing["id"])
        if source is not None:
            details = source.details(weighing["id"]) if source.details else {}
        else:
            record = store.get(weighing["id"]) or {}
            details = {key: record.get(key) for key in ("impedance", "quality", "match", "profile_written", "battery", "scale")}
        return {"measurement": weighing, "details": details}

    async def dismiss_identity(call):
        identity = call.data["identity"]
        if call.data["dismissed"]:
            if identity not in store.dismissed_identities and not any(
                w.get("ms3001_identity") == identity and not w["pending"] and not w["person"]
                for w in timeline.weighings(hass, people)
            ):
                raise error("weighing_not_found")
        await store.async_dismiss_identity(identity, call.data["dismissed"])

    async_register_admin_service(hass, DOMAIN, "dismiss_identity", dismiss_identity, vol.Schema({
        vol.Required("identity"): vol.All(str, vol.Length(min=1)),
        vol.Required("dismissed"): bool,
    }))

    async def ignore_measurement(call):
        weighing = find(call.data["measurement_id"])
        if weighing is None:
            raise error("weighing_not_found")
        if call.data["ignored"] and not weighing["pending"]:
            raise error("only_pending_ignorable")
        await store.async_ignore(weighing["id"], call.data["ignored"])
        return {"measurement": find(weighing["id"])}

    hass.services.async_register(DOMAIN, "list_measurements", list_measurements, schema=vol.Schema({
        vol.Optional("person_id"): str,
        vol.Optional("pending_only", default=False): bool,
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=500)),
    }), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "assign_measurement", assign_measurement, schema=vol.Schema({
        vol.Required("measurement_id"): str,
        vol.Optional("person_id"): vol.Any(None, str),
    }), supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "get_measurement", get_measurement, schema=vol.Schema({
        vol.Required("measurement_id"): str,
    }), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "ignore_measurement", ignore_measurement, schema=vol.Schema({
        vol.Required("measurement_id"): str,
        vol.Optional("ignored", default=True): bool,
    }), supports_response=SupportsResponse.OPTIONAL)


def member_identifier(member_id: str) -> tuple[str, str]:
    return (DOMAIN, f"member_{member_id}")


def sync_member_devices(hass, entry, people):
    """One device per member: their name, and a "Visit" link to the panel. Their figures live in the panel."""
    devices = dr.async_get(hass)
    current = {member_identifier(pid) for pid in people.people}
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not device.identifiers & current:
            devices.async_remove_device(device.id)
    for pid, member in people.people.items():
        devices.async_get_or_create(config_entry_id=entry.entry_id, identifiers={member_identifier(pid)},
                                    name=member["name"], manufacturer="Smart Scale", model=i18n.text(hass, "member_model"),
                                    configuration_url="homeassistant://smart-scale")
    # Members used to carry sensors with their latest figures; the panel shows those now.
    entities = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        if entity.unique_id.startswith("person_"):
            entities.async_remove(entity.entity_id)


class Announcer:
    """Fire EVENT_WEIGHING once each time a weighing is given to a member.

    News is a weighing that appears with an owner (measured now, or filled in from the cloud), or one
    reassigned through assign_measurement. History a source restores, whether it loads before or after
    the household, and owners that appear indirectly (a member linked to their scale identity, the
    Mi Fitness member list arriving) are recorded silently.
    """

    def __init__(self, hass, entry, people):
        self.hass, self.entry, self.people = hass, entry, people
        self.owners: dict[str, str | None] = {}   # every weighing seen so far -> its owner then
        self.restored: set[str] = set()           # sources whose history is recorded
        self.explicit: set[str] = set()           # weighings with a reassignment in flight
        self.restore()
        entry.async_on_unload(async_dispatcher_connect(hass, timeline.SIGNAL, self.changed))

    def expect(self, weighing_id: str) -> None:
        """assign_measurement is about to change this weighing's owner: that change is news."""
        self.explicit.add(weighing_id)

    def restore(self) -> None:
        for name, source in list(timeline.sources(self.hass).items()):
            if name not in self.restored:
                self.restored.add(name)
                self.owners.update({w["id"]: w["person"] for w in source.provider(self.people)})

    @callback
    def changed(self, *_) -> None:
        self.restore()
        for weighing in timeline.weighings(self.hass, self.people):
            weighing_id, person = weighing["id"], weighing["person"]
            known = weighing_id in self.owners
            if known and self.owners[weighing_id] == person:
                continue
            explicit = weighing_id in self.explicit
            self.owners[weighing_id] = person
            self.explicit.discard(weighing_id)
            if person and (not known or explicit):
                self.announce(weighing, person)

    def announce(self, weighing, person) -> None:
        device = dr.async_get(self.hass).async_get_device_by_identifier(member_identifier(person), self.entry.entry_id)
        metrics = {k: v for k, v in (weighing.get("metrics") or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        self.hass.bus.async_fire(EVENT_WEIGHING, {
            "device_id": device.id if device else None, "person_id": person, "name": (self.people.get(person) or {}).get("name"),
            "weighing_id": weighing["id"], "measured_at": weighing["measured_at"], "source": weighing["source"],
            "weight_kg": weighing["weight_kg"], "metrics": metrics,
        })


def member_data(people, call, member_id=None):
    """The same validation as the member form; the panel and actions share it."""
    try:
        data = people_mod.clean({**call.data, "male": call.data["sex"] == "male"})
    except ValueError as exc:
        raise error("invalid_profile") from exc
    links = people_mod.identity_links(people.get(member_id) or {})
    patch = dict(call.data.get("identity_links", {}))
    if "ms3001_person" in call.data:
        patch.setdefault("xiaomi_mi_fitness", (call.data["ms3001_person"] or "").strip() or None)
    for provider, identity in patch.items():
        if identity:
            links[provider] = identity
        else:
            links.pop(provider, None)
    data["identity_links"] = links
    if (other := people_mod.link_conflict(people, data, member_id)) is not None:
        raise error("linked_elsewhere", name=other)
    return call.data["name"], data


def register_member_services(hass, entry, people):
    """Admin actions behind the sidebar panel. A change reloads the entry, which rebuilds the devices."""
    def known(member_id):
        if people.get(member_id) is None:
            raise error("unknown_member")
        return member_id

    def changed():
        hass.config_entries.async_schedule_reload(entry.entry_id)

    async def add_member(call):
        name, data = member_data(people, call)
        member_id = await people.async_add(name, data)
        changed()
        return {"member_id": member_id}

    async def import_members(call):
        profiles = []
        for row in call.data["members"]:
            try:
                profile = people_mod.clean({**row, "male": row["sex"] == "male"})
            except ValueError as exc:
                raise error("invalid_profile") from exc
            profiles.append((row["identity"], row["name"], profile))
        created = await people.async_import(call.data["provider"], profiles)
        if created:
            changed()
        return {"created": created, "skipped": len(profiles) - created}

    profile_fields = {key: value for key, value in MEMBER_FIELDS.items() if key not in ("identity_links", "ms3001_person")}
    async_register_admin_service(hass, DOMAIN, "import_members", import_members, vol.Schema({
        vol.Required("provider"): vol.All(str, vol.Match(r"^[a-z][a-z0-9_]*$")),
        vol.Required("members"): vol.All([{
            **profile_fields, vol.Required("identity"): vol.All(str, vol.Strip, vol.Length(min=1)),
        }], vol.Length(min=1)),
    }), supports_response=SupportsResponse.ONLY)

    async def update_member(call):
        member_id = known(call.data["member_id"])
        name, data = member_data(people, call, member_id)
        await people.async_update(member_id, name, data)
        changed()
        return {"member_id": member_id}

    async def link_member_identity(call):
        member_id = known(call.data["member_id"])
        member = people.get(member_id)
        provider, identity = call.data["provider"], call.data["identity"]
        links = people_mod.identity_links(member)
        if provider in links:
            if links[provider] == identity:
                return
            raise error("provider_already_linked")
        links[provider] = identity
        if (other := people_mod.link_conflict(people, {"identity_links": links}, member_id)) is not None:
            raise error("linked_elsewhere", name=other)
        member.pop("ms3001_person", None)
        await people.async_update(member_id, member["name"], {**member, "identity_links": links})
        changed()

    async_register_admin_service(hass, DOMAIN, "link_member_identity", link_member_identity, vol.Schema({
        vol.Required("member_id"): str, vol.Required("provider"): vol.All(str, vol.Match(r"^[a-z][a-z0-9_]*$")),
        vol.Required("identity"): vol.All(str, vol.Strip, vol.Length(min=1)),
    }))

    async def remove_member(call):
        await people.async_remove(known(call.data["member_id"]))
        changed()

    async_register_admin_service(hass, DOMAIN, "add_member", add_member, vol.Schema(MEMBER_FIELDS),
                                 supports_response=SupportsResponse.OPTIONAL)
    async_register_admin_service(hass, DOMAIN, "update_member", update_member,
                                 vol.Schema({vol.Required("member_id"): str, **MEMBER_FIELDS}),
                                 supports_response=SupportsResponse.OPTIONAL)
    async_register_admin_service(hass, DOMAIN, "remove_member", remove_member,
                                 vol.Schema({vol.Required("member_id"): str}))


def unregister_services(hass):
    for name in SERVICES:
        hass.services.async_remove(DOMAIN, name)


def _remove_device(hass, entry, keys):
    # A member is removed in the panel; deleting their device here would only bring it back.
    people = hass.data.get(DOMAIN, {}).get("people")
    return not people or not keys & {f"member_{pid}" for pid in people.members}


def _brand():
    from ..brand import Brand
    from ..const import MODEL_HOUSEHOLD
    from .flow import HouseholdFlow
    return Brand(model=MODEL_HOUSEHOLD, setup=async_setup_entry, flow=HouseholdFlow,
                 remove_device=_remove_device)


BRAND = _brand()
