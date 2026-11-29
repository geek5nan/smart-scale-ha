"""What one kind of config entry provides. The integration's shared files only read this.

A brand is one config entry type: a scale maker (its scales are devices under the
entry) or the household. Each package under scales/ (and household/) defines a
BRAND, and registry.py lists them. Adding a scale means writing its package and
adding one line to the registry; nothing else outside the package changes.
"""
from dataclasses import dataclass, field
from typing import Awaitable, Callable


@dataclass(frozen=True)
class Brand:
    # entry.data["model"]; also the prefix of its strings (e.g. "<model>_no_options")
    model: str
    # async (hass, entry): start collecting; raise ConfigEntryNotReady while hardware is missing
    setup: Callable[..., Awaitable[None]]
    # "sensor" / "binary_sensor" -> (hass, entry, async_add_entities), sync or async
    platforms: dict[str, Callable] = field(default_factory=dict)
    # A ConfigFlow mixin with this brand's steps (async_step_<id>), or None
    flow: type | None = None
    # The step offered in "Add entry"; its menu label is config.step.user.menu_options.<id>
    add_step: str | None = None
    # The step Reconfigure starts; None aborts with "<model>_no_options"
    reconfigure_step: str | None = None
    # (hass, entry, identifiers of one device) -> may the user delete it; default yes
    remove_device: Callable | None = None
    # async (hass, entry) when the user deletes the entry: dispose of what only it used
    remove_entry: Callable[..., Awaitable[None]] | None = None
    # Maps physical device identifiers to the HA removal target the panel may offer.
    panel_removal: Callable | None = None
    # Names of its weighing sources; each needs a label under "backend.sources" in frontend/i18n/*.json.
    # A stored weighing's source is the part of its "scale" before the colon ("afu" for "afu:<address>").
    sources: tuple[str, ...] = ()
