"""One config flow for every brand; each brand's steps live in its own package (registry.py)."""
from homeassistant import config_entries

from .const import DOMAIN
from .registry import BRANDS, brand_of


class SmartScaleFlow(*(b.flow for b in BRANDS.values() if b.flow), config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=[b.add_step for b in BRANDS.values() if b.add_step])

    async def async_step_reconfigure(self, user_input=None):
        brand = brand_of(self._get_reconfigure_entry())
        if not brand.reconfigure_step:
            return self.async_abort(reason=f"{brand.model}_no_options")
        return await getattr(self, f"async_step_{brand.reconfigure_step}")(user_input)
