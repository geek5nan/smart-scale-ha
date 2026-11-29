"""Raw weighings that scales without on-device identity hand to Home Assistant.

A scale adds a record with at least scale ("<brand>:<address>"), measured_at,
weight_kg and person; HA matching, body composition and the panel then work
for it with no further code.

Body composition is not stored: it is recomputed from the raw record and the
assigned person's current profile, so re-assigning a weighing or correcting a
birth date updates every figure.
"""
import uuid

from homeassistant.helpers.storage import Store
from homeassistant.util import dt

from ..const import DOMAIN, STORE_MEASUREMENTS
from . import bodycomp, people as people_mod
from .timeline import SIGNAL  # noqa: F401 - re-exported for the scales


class Measurements:
    def __init__(self, hass):
        self._store = Store(hass, 1, STORE_MEASUREMENTS, private=True, atomic_writes=True)
        self.dismissed_identities: set[str] = set()
        self.records: list[dict] = []
        # Pending weighings someone dismissed (a guest), from any scale. Only hidden in HA.
        self.ignored: set[str] = set()
        # Owners given in HA to weighings another scale keeps (id -> member id).
        self.assignments: dict[str, str] = {}

    async def async_load(self):
        data = (await self._store.async_load()) or {}
        self.records = data.get("records", [])
        self.dismissed_identities = set(data.get("dismissed_identities", []))
        self.ignored = set(data.get("ignored", []))
        self.assignments = dict(data.get("assignments", {}))

    async def _save(self):
        await self._store.async_save({"records": self.records, "ignored": sorted(self.ignored),
                                      "dismissed_identities": sorted(self.dismissed_identities),
                                      "assignments": self.assignments})

    async def async_assign_external(self, weighing_id: str, person_id):
        """Record (or clear, with None) the owner of a weighing whose record another scale keeps."""
        if person_id:
            self.assignments[weighing_id] = person_id
        else:
            self.assignments.pop(weighing_id, None)
        await self._save()

    async def async_dismiss_identity(self, identity: str, dismissed: bool):
        if (identity in self.dismissed_identities) != dismissed:
            (self.dismissed_identities.add if dismissed else self.dismissed_identities.discard)(identity)
            await self._save()

    async def async_ignore(self, weighing_id: str, ignored: bool = True):
        if (weighing_id in self.ignored) != ignored:
            (self.ignored.add if ignored else self.ignored.discard)(weighing_id)
            await self._save()

    def get(self, measurement_id):
        return next((r for r in self.records if r["id"] == measurement_id), None)

    async def async_add(self, record: dict) -> dict:
        record = {"id": uuid.uuid4().hex[:12], **record}
        self.records.append(record)
        await self._save()
        return record

    async def async_assign(self, measurement_id, person_id):
        record = self.get(measurement_id)
        if record is None:
            raise KeyError(measurement_id)
        record["person"] = person_id
        record["assigned_by"] = "user"
        await self._save()
        return record

    async def async_forget_person(self, person_id):
        """A removed member's weighings go back to pending."""
        for record in self.records:
            if record.get("person") == person_id:
                record["person"] = None
        self.assignments = {k: v for k, v in self.assignments.items() if v != person_id}
        await self._save()

    def for_person(self, person_id, scale=None):
        return [r for r in self.records if r.get("person") == person_id and (scale is None or r["scale"] == scale)]

    def weighings(self, people: people_mod.People) -> list[dict]:
        """This store as a timeline source: HA decides the owner, so HA can change it."""
        result = []
        for record in self.records:
            person = people.get(record.get("person"))
            # "afu:<address>" -> "afu": the brand that measured it, for the panel's label
            result.append({**record, "source": record["scale"].partition(":")[0], "stored": True, "person": record["person"] if person else None,
                           "person_name": person["name"] if person else None, "pending": person is None,
                           "reassignable": True, "metrics": metrics(record, person)})
        return result

    def recent_lows(self, person_id, scale, count=5, exclude=None) -> list[float]:
        """Low-frequency impedance of the member's recent good readings, the one being judged excluded."""
        lows = [r["impedance"][0] for r in self.for_person(person_id, scale)
                if r.get("impedance") and r.get("quality") == "ok" and r["id"] != exclude]
        return lows[-count:]


def metrics(record: dict, person: dict | None) -> dict:
    """Weight, plus BMI and body composition once the weighing belongs to someone."""
    result = {"weight": record["weight_kg"]}
    if person is None:
        return result
    profile = people_mod.profile(person, dt.parse_datetime(record["measured_at"]).date())
    usable = record.get("impedance") if record.get("quality") == "ok" else None
    return result | bodycomp.estimate(profile, record["weight_kg"], usable[0] if usable else None)


async def async_get(hass) -> Measurements:
    """The one shared store. Scale and household entries set up concurrently, so the
    loading task is cached before the first await; a second instance would miss
    weighings the other records and could overwrite them on save."""
    data = hass.data.setdefault(DOMAIN, {})
    if "measurements_loading" not in data:
        async def load():
            store = Measurements(hass)
            try:
                await store.async_load()
            except Exception:
                data.pop("measurements_loading", None)  # let the next caller try again
                raise
            data["measurements"] = store
            return store
        data["measurements_loading"] = hass.async_create_task(load(), "smart_scale load measurements")
    return await data["measurements_loading"]
