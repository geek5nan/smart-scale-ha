"""Entity platforms: each brand adds its own entities."""
import inspect

from .registry import brand_of


async def add_entities(platform, hass, entry, async_add_entities):
    if add := brand_of(entry).platforms.get(platform):
        result = add(hass, entry, async_add_entities)
        if inspect.isawaitable(result):
            await result
