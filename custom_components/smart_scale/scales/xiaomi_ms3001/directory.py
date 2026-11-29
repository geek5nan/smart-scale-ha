"""Admin-only directory for creating or linking local household members."""
import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.helpers.service import async_register_admin_service

from ...const import DOMAIN
from ...errors import error
from ...vendors.xiaomi.household_directory import directory_entries
from ...vendors.xiaomi.session import FitnessClient, load_session
from .binding import device_id
from .config import CLOUD_ENABLED, settings

ACTION = "list_xiaomi_household_identities"


def register_directory(hass, entry):
    config = settings(entry)
    if not config.get(CLOUD_ENABLED, True) and "member_directory_snapshot" not in config:
        return

    async def read(call):
        if not config.get(CLOUD_ENABLED, True):
            return {"members": config["member_directory_snapshot"]}
        session = await load_session(hass)
        if not session:
            raise error("mi_fitness_signed_out")
        client = FitnessClient(hass, session, lambda: entry.async_start_reauth(hass))
        rows = await client.fetch("account/list", {"uid": int(session["uid"]), "did": device_id(config)})
        return {"members": directory_entries(rows, session["uid"], hass.config.time_zone)}

    async_register_admin_service(hass, DOMAIN, ACTION, read, vol.Schema({}), supports_response=SupportsResponse.ONLY)
    entry.async_on_unload(lambda: hass.services.async_remove(DOMAIN, ACTION))
