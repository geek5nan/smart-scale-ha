"""The household entry is created by the integration itself (people.async_ensure_household)."""
from .. import i18n
from ..const import HOUSEHOLD_UNIQUE_ID, MODEL_HOUSEHOLD


class HouseholdFlow:
    """Mixed into the integration's ConfigFlow. Its title starts with an emoji (frontend/i18n)
    so it sorts above the brands on the integration page."""

    async def async_step_import(self, data):
        if data.get("model") != MODEL_HOUSEHOLD:
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(HOUSEHOLD_UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=await i18n.async_text(self.hass, "titles.household"), data={"model": MODEL_HOUSEHOLD})
