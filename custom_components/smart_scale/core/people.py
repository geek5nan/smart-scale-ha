"""Household members, kept in Home Assistant's storage and edited in the sidebar panel.

Each member is a device of the household entry (household.sync_member_devices). The
body profile (sex, birth year and month, height) lives here: Home Assistant's
own person has only a name and a login.
"""
from datetime import date

from homeassistant import config_entries

import uuid

from homeassistant.helpers.storage import Store

from ..const import DOMAIN, HOUSEHOLD_UNIQUE_ID, MODEL_HOUSEHOLD, STORE_MEMBERS
from .bodycomp import Profile

FIELDS = ("male", "birth_year", "birth_month", "height_cm", "reference_weight_kg")
MID_YEAR = 7  # an unknown birth month counts from July: at most half a year off


def age(person: dict, day: date) -> int:
    """Whole years on the given day, from birth year and (optional) month."""
    month = person.get("birth_month") or MID_YEAR
    return day.year - int(person["birth_year"]) - (day.month < month)


def profile(person: dict, day: date) -> Profile:
    return Profile(male=bool(person["male"]), age=age(person, day), height_cm=float(person["height_cm"]))


def clean(fields: dict) -> dict:
    """Validated member data, without the name."""
    person = {key: fields.get(key) for key in FIELDS}
    person["male"] = bool(person["male"])
    person["birth_year"] = int(person["birth_year"])
    person["birth_month"] = int(person["birth_month"]) if person["birth_month"] not in (None, "") else None
    if person["birth_month"] is not None and not 1 <= person["birth_month"] <= 12:
        raise ValueError("invalid month")
    person["height_cm"] = float(person["height_cm"])
    if not 50 <= person["height_cm"] <= 250 or not 1 <= age(person, date.today()) <= 120:
        raise ValueError("invalid person")
    if person["reference_weight_kg"] in (None, ""):
        person["reference_weight_kg"] = None
    else:
        person["reference_weight_kg"] = float(person["reference_weight_kg"])
    return person


def identity_links(member: dict) -> dict[str, str]:
    """Provider -> provider-scoped identity. Read older profiles without rewriting their history."""
    links = dict(member.get("identity_links") or {})
    if member.get("ms3001_person"):
        links.setdefault("xiaomi_mi_fitness", member["ms3001_person"])
    return links


def link_conflict(people, data: dict, member_id=None) -> str | None:
    for provider, identity in identity_links(data).items():
        other = people.linked(provider).get(identity)
        if other is not None and other != member_id:
            return people.get(other)["name"]
    return None


def household_entry(hass):
    return next((e for e in hass.config_entries.async_entries(DOMAIN)
                 if e.data.get("model") == MODEL_HOUSEHOLD), None)


async def async_ensure_household(hass):
    """Every scale needs the household entry (members, actions, panel); create it once.

    Safe to call from entries setting up together: the import flow's unique ID lets only one through."""
    if household_entry(hass) is None and not any(
            flow["context"].get("unique_id") == HOUSEHOLD_UNIQUE_ID
            for flow in hass.config_entries.flow.async_progress_by_handler(DOMAIN)):
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_IMPORT}, data={"model": MODEL_HOUSEHOLD})


class People:
    def __init__(self, hass):
        self.hass = hass
        self._store = Store(hass, 1, STORE_MEMBERS, private=True, atomic_writes=True)
        self.members: dict[str, dict] = {}

    async def async_load(self):
        self.members = ((await self._store.async_load()) or {}).get("members", {})

    async def _save(self):
        await self._store.async_save({"members": self.members})

    @property
    def people(self) -> dict[str, dict]:
        return {pid: self.get(pid) for pid in self.members}

    def get(self, person_id):
        member = self.members.get(person_id)
        if member is None:
            return None
        return {**member, "identity_links": identity_links(member)}

    def linked(self, field: str) -> dict[str, str]:
        """External id -> member id, e.g. a scale member -> household member."""
        return {identity: pid for pid, member in self.members.items()
                if (identity := identity_links(member).get(field))}

    def choices(self) -> dict[str, str]:
        return {pid: p["name"] for pid, p in sorted(self.members.items(), key=lambda i: i[1]["name"])}

    async def async_add(self, name: str, data: dict) -> str:
        member_id = uuid.uuid4().hex[:12]
        self.members[member_id] = {**data, "name": name}
        await self._save()
        return member_id

    async def async_import(self, provider, profiles):
        """Create each unlinked external identity once, in one household save."""
        linked = self.linked(provider)
        additions = {}
        for identity, name, profile in profiles:
            if identity in linked:
                continue
            pid = uuid.uuid4().hex[:12]
            linked[identity] = pid
            additions[pid] = {**profile, "name": name, "identity_links": {provider: identity}}
        if additions:
            self.members.update(additions)
            try:
                await self._save()
            except Exception:
                for pid, member in additions.items():
                    if self.members.get(pid) is member:
                        del self.members[pid]
                raise
        return len(additions)

    async def async_update(self, member_id: str, name: str, data: dict):
        self.members[member_id] = {**data, "name": name}
        await self._save()

    async def async_remove(self, member_id: str):
        self.members.pop(member_id, None)
        await self._save()


async def async_get(hass) -> People:
    """The one shared member list, loaded once (scale and household entries set up concurrently)."""
    data = hass.data.setdefault(DOMAIN, {})
    if "people_loading" not in data:
        async def load():
            people = People(hass)
            await people.async_load()
            data["people"] = people
            return people
        data["people_loading"] = hass.async_create_task(load(), "smart_scale load members")
    return await data["people_loading"]
