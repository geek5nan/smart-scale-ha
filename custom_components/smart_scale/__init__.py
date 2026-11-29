"""Smart Scale: Bluetooth body scales in Home Assistant.

One config entry per brand (registry.py), its scales devices directly under it,
plus the household members' entry; one folder per scale model under scales/.
"""
from .registry import brand_of

PLATFORMS = ["binary_sensor", "sensor"]


async def async_setup_entry(hass, entry):
    from . import i18n
    from .const import MODEL_HOUSEHOLD
    from .core import people
    await i18n.async_load(hass)
    await brand_of(entry).setup(hass, entry)
    if entry.data.get("model") != MODEL_HOUSEHOLD:
        # Members, their actions and the panel live in one household entry shared by every scale.
        await people.async_ensure_household(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    if remove := brand_of(entry).remove_entry:
        await remove(hass, entry)


async def async_remove_config_entry_device(hass, entry, device):
    from .const import DOMAIN
    remove = brand_of(entry).remove_device
    keys = {key for domain, key in device.identifiers if domain == DOMAIN}
    return remove(hass, entry, keys) if remove else True
