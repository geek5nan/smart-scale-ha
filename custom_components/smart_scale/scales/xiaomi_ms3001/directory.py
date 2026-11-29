"""Admin-only directory for creating or linking local household members."""
import voluptuous as vol
from homeassistant.core import SupportsResponse

from ...core.entry_actions import register
from .instance import suffix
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
            if "weight_for" in call.data:
                return {"weight_kg": None}
            return {"members": config["member_directory_snapshot"]}
        session = await load_session(hass, suffix(entry))
        if not session:
            raise error("mi_fitness_signed_out")
        client = FitnessClient(hass, session, lambda: entry.async_start_reauth(hass), suffix(entry))
        rows = await client.fetch("account/list", {"uid": int(session["uid"]), "did": device_id(config)})
        members = directory_entries(rows, session["uid"], hass.config.time_zone)
        if identity := call.data.get("weight_for"):
            if not any(member["identity"] == identity for member in members):
                raise error("unknown_mi_member")
            uid, virtual = identity.split(":")
            account = uid if virtual == "0" else virtual
            reports = await client.fetch("list", {"accountId": account, "page": 1, "pageSize": 1})
            row = reports[0] if reports else {}
            weight = row.get("weight")
            if str(row.get("accountId")) != account or not isinstance(weight, (int, float)) or not 2 <= weight <= 300:
                return {"weight_kg": None}
            return {"weight_kg": weight}
        return {"members": members}

    register(hass, entry, ACTION, read, admin=True, schema=vol.Schema({vol.Optional("weight_for"): str}), supports_response=SupportsResponse.ONLY)
