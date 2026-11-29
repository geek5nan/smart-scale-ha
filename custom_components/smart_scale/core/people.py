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

FIELDS = ("male", "birth_year", "birth_month", "height_cm", "reference_weight_kg", "ms3001_person")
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
    # The Mi Fitness member whose MS3001 weighings are this person's.
    person["ms3001_person"] = str(person["ms3001_person"]).strip() or None if person["ms3001_person"] else None
    return person


def link_conflict(people, data: dict, member_id=None) -> str | None:
    """A scale member belongs to one household member at most: the name of the other one, if any."""
    link = data.get("ms3001_person")
    if not link:
        return None
    other = next((p for pid, p in people.people.items() if pid != member_id and p.get("ms3001_person") == link), None)
    return other["name"] if other else None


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
        return {pid: dict(member) for pid, member in self.members.items()}

    def get(self, person_id):
        return dict(self.members[person_id]) if person_id in self.members else None

    def linked(self, field: str) -> dict[str, str]:
        """External id -> member id, e.g. a scale member -> household member."""
        return {p[field]: pid for pid, p in self.members.items() if p.get(field)}

    def choices(self) -> dict[str, str]:
        return {pid: p["name"] for pid, p in sorted(self.members.items(), key=lambda i: i[1]["name"])}

    async def async_add(self, name: str, data: dict) -> str:
        member_id = uuid.uuid4().hex[:12]
        self.members[member_id] = {**data, "name": name}
        await self._save()
        return member_id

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
