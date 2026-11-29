"""Every household weighing from every scale, in one shape.

Each scale registers a source: a callable that returns its weighings already
mapped to household members. The panel, the member sensors and weight matching
read this merged list, so a weighing on one scale also moves the reference
weight used to recognise people on another.

A weighing is a dict with: id, source, measured_at (ISO, with offset),
weight_kg, person (household member id or None), person_name, pending (needs
someone to say who it was), quality, metrics, and source specific extras.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from homeassistant.util import dt

from ..const import DOMAIN

SIGNAL = DOMAIN + "_measurements"


@dataclass(frozen=True)
class Source:
    provider: Callable  # (people) -> list of weighings
    # async (hass, call, weighing id, member id or None, member dict or None) for weighings the scale's
    # own records keep; None if HA's measurement store owns them
    assign: Callable | None = None
    # () -> {"label", "identity_provider", "directory_action", "link_choices": {external id: name}, "claim": bool} for the panel
    info: Callable | None = None
    # (weighing id) -> {"parameters": {...}, ...}: everything the scale reported, for a details view
    details: Callable | None = None


def sources(hass) -> dict[str, Source]:
    return hass.data.setdefault(DOMAIN, {}).setdefault("sources", {})


def register(hass, name: str, provider: Callable, assign: Callable | None = None,
             info: Callable | None = None, details: Callable | None = None) -> Callable:
    """Add a source; returns the function that removes it again."""
    source = sources(hass)[name] = Source(provider, assign, info, details)

    def remove():
        if sources(hass).get(name) is source:
            del sources(hass)[name]
    return remove


def source_of(hass, weighing_id: str) -> Source | None:
    """The source owning an id of the form "<source>:<key>"; plain ids belong to HA's own store."""
    name, _, rest = weighing_id.partition(":")
    return sources(hass).get(name) if rest else None


def _when(item) -> datetime:
    return dt.parse_datetime(item["measured_at"]) or datetime.min.replace(tzinfo=dt.UTC)


def weighings(hass, people) -> list[dict]:
    """All weighings, oldest first."""
    items = [item for source in list(sources(hass).values()) for item in source.provider(people)]
    return sorted(items, key=_when)


def for_person(hass, people, person_id) -> list[dict]:
    return [w for w in weighings(hass, people) if w["person"] == person_id]


def references(hass, people, now: datetime | None = None) -> dict[str, tuple[float, float | None]]:
    """Per member: (reference kg, days since that weighing). The latest weighing on
    any scale, however old; the entered reference weight only before the first one."""
    now = now or dt.utcnow()
    refs = {pid: (float(p["reference_weight_kg"]), None)
            for pid, p in people.people.items() if p.get("reference_weight_kg")}
    for item in weighings(hass, people):
        if item["person"] in people.people:
            refs[item["person"]] = (item["weight_kg"], max(0.0, (now - _when(item)) / timedelta(days=1)))
    return refs
