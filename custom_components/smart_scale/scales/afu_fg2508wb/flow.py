"""FG2508WB discovery: each scale is added to the AFU brand entry's addresses."""
import voluptuous as vol
from homeassistant.components import bluetooth

from ... import i18n
from ...const import DOMAIN, MODEL_AFU

LOCAL_NAME = "AFU-WL-TZ-A1"
# Apple iBeacon prefix and the scale's beacon UUID; it advertises only while someone stands on it.
IBEACON = bytes([0x02, 0x15]) + bytes.fromhex("c5b80ae6fb1645738608dfc5f4f07422")


def title(address):
    return f"FG2508WB {address[-5:]}"


def brand_entry(hass):
    return next((e for e in hass.config_entries.async_entries(DOMAIN) if e.data.get("model") == MODEL_AFU), None)


def is_afu(info):
    return info.name == LOCAL_NAME or info.manufacturer_data.get(76, b"").startswith(IBEACON)


class AfuFlow:
    """Mixed into the integration's ConfigFlow."""

    async def async_step_bluetooth(self, discovery_info):
        # Often discovered by its iBeacon alone, whose name is just the address.
        name = discovery_info.name if discovery_info.name and discovery_info.name != discovery_info.address else None
        return await self._afu_found(discovery_info.address, name)

    async def async_step_afu_search(self, user_input=None):
        """Added by hand: look for a scale someone is standing on right now."""
        brand = brand_entry(self.hass)
        known = set(brand.data.get("addresses", [])) if brand else set()
        errors = {}
        if user_input is not None:
            found = sorted({info.address for info in bluetooth.async_discovered_service_info(self.hass, connectable=True)
                            if is_afu(info) and info.address not in known})
            if len(found) == 1:
                return await self._afu_found(found[0], None)
            if found:
                self.afu_found = found
                return await self.async_step_afu_choose()
            errors["base"] = "afu_not_found"
        return self.async_show_form(step_id="afu_search", data_schema=vol.Schema({}), errors=errors)

    async def async_step_afu_choose(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="afu_choose", data_schema=vol.Schema({
                vol.Required("address"): vol.In({a: title(a) for a in self.afu_found})}))
        return await self._afu_found(user_input["address"], None)

    async def _afu_found(self, address, name):
        self.afu_address = address
        # A scale found by hand may also be waiting in "Discovered"; don't refuse it for that.
        await self.async_set_unique_id(address, raise_on_progress=self.source == "bluetooth")
        brand = brand_entry(self.hass)
        if brand and address in brand.data.get("addresses", []):
            return self.async_abort(reason="already_configured")
        self.context["title_placeholders"] = {"name": name or title(address)}
        return await self.async_step_afu_confirm()

    async def async_step_afu_confirm(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="afu_confirm", data_schema=vol.Schema({}))
        if (brand := brand_entry(self.hass)) is not None:
            if self.afu_address in brand.data.get("addresses", []):
                return self.async_abort(reason="already_configured")
            # The entry's update listener reloads it, which starts the new scale's collector.
            self.hass.config_entries.async_update_entry(
                brand, data={**brand.data, "addresses": [*brand.data.get("addresses", []), self.afu_address]})
            return self.async_abort(reason="afu_added")
        await self.async_set_unique_id(MODEL_AFU, raise_on_progress=False)
        return self.async_create_entry(description="scale_ready", title=await i18n.async_text(self.hass, "titles.afu"), data={"model": MODEL_AFU, "addresses": [self.afu_address]})
