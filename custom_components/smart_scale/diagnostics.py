"""Download diagnostics on an entry: what a bug report needs, without keys, accounts, names or readings."""
from collections import Counter

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, model
from .core import timeline

# Bluetooth keys, Xiaomi account and device ids, and scale addresses stay out of reports.
REDACT = {"member_directory_snapshot", "binding", "key", "uid", "mac", "device_id", "did", "addresses", "address", "serial", "sn",
          "pass_token", "ssecurity", "cookies"}


async def async_get_config_entry_diagnostics(hass, entry):
    """Settings and status only. No reading, timestamp or name of any household member: exports end up
    attached to public issues, so weighings are summarised as counts per source."""
    people = hass.data.get(DOMAIN, {}).get("people")
    weighings = timeline.weighings(hass, people) if people else []
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    sources: dict[str, Counter] = {}
    for w in weighings:
        counts = sources.setdefault(w.get("source") or "unknown", Counter())
        counts["weighings"] += 1
        counts["assigned" if w.get("person") else "ignored" if w.get("ignored") else "pending"] += 1
        counts[f"quality_{w.get('quality') or 'none'}"] += 1
        counts["with_body_composition"] += 1 if len(w.get("metrics") or {}) > 1 else 0
    return {
        "model": model(entry),
        "entry": async_redact_data(dict(entry.data), REDACT),
        "devices": [{"model": d.model, "manufacturer": d.manufacturer, "sw_version": d.sw_version} for d in devices],
        "sources": sorted(timeline.sources(hass)),
        "household_members": len(people.members) if people else None,
        "weighings": {name: dict(counts) for name, counts in sorted(sources.items())},
    }
