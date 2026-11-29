"""Xiaomi MS3001: local history, optional Bluetooth direct read and Mi Fitness actions."""
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .instance import suffix
from ...const import DOMAIN, MS3001_DEVICE
from .config import CLOUD_ENABLED, settings
from . import history, reconcile


async def async_setup_entry(hass, entry):
    from .binding import device_id, load_binding
    config = settings(entry)
    if (config.get(CLOUD_ENABLED, True) or config.get("ble_enabled")) and not device_id(config).isdecimal():
        raise ConfigEntryNotReady("Get the Bluetooth key again under Reconfigure on the Xiaomi entry")

    def clear_history():
        hass.data.pop(history.DOMAIN + suffix(entry), None)

    entry.async_on_unload(clear_history)
    binding = None
    if config.get("ble_enabled"):
        from homeassistant.setup import async_setup_component
        if not await async_setup_component(hass, "bluetooth", {}):
            raise ConfigEntryNotReady("Waiting for Home Assistant Bluetooth")
        from . import ble_input
        try:
            binding = await hass.async_add_executor_job(load_binding, hass, config)
        except (OSError, ValueError) as exc:
            raise ConfigEntryNotReady("Get the Bluetooth key again under Reconfigure on the Xiaomi entry") from exc
    ingest = await history.setup(hass, entry, owner_uid=binding[0] if binding else None)
    from .directory import register_directory
    register_directory(hass, entry)
    from .binding import register_binding_action
    register_binding_action(hass, entry)
    from ...vendors.xiaomi.account_settings import register_account

    async def signed_out():
        for flow in list(entry.async_get_active_flows(hass, {"reauth", "reconfigure"})):
            hass.config_entries.flow.async_abort(flow["flow_id"])
        hass.config_entries.async_update_entry(entry, data={**entry.data, CLOUD_ENABLED: False,
            "upload_to_mi_fitness": False, "upload_since": None})
        await hass.config_entries.async_reload(entry.entry_id)

    register_account(hass, entry, suffix(entry), signed_out)
    register_household_source(hass, entry)
    if binding:
        ble_input.setup(hass, entry, binding, ingest)
    if config.get(CLOUD_ENABLED, True):
        try:
            await reconcile.setup(hass, entry, ingest)
        except ConfigEntryAuthFailed:
            entry.async_start_reauth(hass)
        else:
            entry.async_on_unload(lambda: reconcile.unload(hass, suffix(entry)))


def register_household_source(hass, entry):
    """MS3001 weighings join the household timeline; archive changes refresh members and the panel."""
    from homeassistant.core import callback
    from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
    from ...core import timeline
    from . import household as ms3001_household

    @callback
    def changed():
        async_dispatcher_send(hass, timeline.SIGNAL)

    scope = suffix(entry)
    from functools import partial
    entry.async_on_unload(timeline.register(hass, ms3001_household.SOURCE + scope, ms3001_household.provider(hass, scope),
                                            assign=partial(ms3001_household.claim, scope=scope, entry_id=entry.entry_id), info=lambda: ms3001_household.info(hass, entry.entry_id),
                                            details=lambda weighing_id: ms3001_household.details(hass, weighing_id, scope)))
    entry.async_on_unload(async_dispatcher_connect(hass, history.DOMAIN + scope, changed))
    entry.async_on_unload(changed)


def device_info(entry):
    from homeassistant.helpers.device_registry import DeviceInfo
    return DeviceInfo(identifiers={(DOMAIN, MS3001_DEVICE + suffix(entry))}, name=entry.title if suffix(entry) else None, translation_key="ms3001",
                      manufacturer="Xiaomi", model="XMTZC01YM")


def add_entities(hass, entry, async_add_entities):
    from .sensor import add_entities as add_scale_entities
    add_scale_entities(entry, async_add_entities, device_info(entry))


def _remove_device(hass, entry, keys):
    return MS3001_DEVICE + suffix(entry) not in keys  # the scale itself stays while the entry exists


def _add_binary_sensors(hass, entry, async_add_entities):
    from .binary_sensor import add_entities as add_binary
    add_binary(entry, async_add_entities, device_info(entry))


async def _remove_entry(hass, entry):
    """Remove the Mi Fitness sign-in belonging to this scale."""
    from ...vendors.xiaomi.session import async_clear_session
    await async_clear_session(hass, suffix(entry))


def _brand():
    from ...brand import Brand
    from ...const import MODEL_XIAOMI
    from .flow import Ms3001Flow
    return Brand(model=MODEL_XIAOMI, setup=async_setup_entry, flow=Ms3001Flow, add_step="ms3001",
                 reconfigure_step="ms3001_reconfigure", remove_device=_remove_device, remove_entry=_remove_entry,
                 platforms={"sensor": add_entities, "binary_sensor": _add_binary_sensors},
                 panel_removal=lambda entry, keys: "entry" if MS3001_DEVICE + suffix(entry) in keys else None,
                 sources=("ms3001",))


BRAND = _brand()
