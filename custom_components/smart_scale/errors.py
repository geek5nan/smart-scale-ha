"""Errors shown to the user, translated through the "exceptions" section of strings.json."""
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN


def error(key: str, **placeholders) -> HomeAssistantError:
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key,
                              translation_placeholders={k: str(v) for k, v in placeholders.items()} or None)
