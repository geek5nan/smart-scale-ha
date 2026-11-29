from .platform import add_entities


async def async_setup_entry(hass, entry, async_add_entities):
    await add_entities("binary_sensor", hass, entry, async_add_entities)
