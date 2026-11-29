"""Text Home Assistant's own translations cannot carry: entry titles, labels and notifications.

It lives in frontend/i18n/<language>.json under "backend", beside the panel's text, so
both sides are translated in one place. "{0}"-style placeholders take positional values.
"""
import json
from pathlib import Path

FILES = Path(__file__).resolve().parent / "frontend" / "i18n"
LANGUAGES = ("en", "zh-Hans")
_loaded: dict[str, dict] = {}


def language(hass) -> str:
    return "zh-Hans" if (hass.config.language or "").startswith("zh") else "en"


async def async_load(hass) -> None:
    if len(_loaded) < len(LANGUAGES):
        def read():
            return {lang: json.loads((FILES / f"{lang}.json").read_text("utf-8"))["backend"] for lang in LANGUAGES}
        _loaded.update(await hass.async_add_executor_job(read))


def text(hass, key: str, *values):
    """Text in Home Assistant's language; async_load must have run (it does at setup)."""
    node = _loaded[language(hass)]
    for part in key.split("."):
        node = node[part]
    return node.format(*values) if values else node


async def async_text(hass, key: str, *values):
    await async_load(hass)
    return text(hass, key, *values)
