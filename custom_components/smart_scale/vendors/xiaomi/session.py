"""The saved Mi Fitness session, and requests that renew it when it expires."""
import asyncio
import logging
from typing import Callable

import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from ...const import STORE_SESSION
from ...errors import error
from .fitness import URL, SessionExpired, decode_response, request_form

_LOG = logging.getLogger(__name__)


def session_store(hass, scope=""):
    return Store(hass, 1, STORE_SESSION + scope, private=True, atomic_writes=True)


def _write_lock(hass, scope):
    locks = hass.data.setdefault("smart_scale_session_write_locks", {})
    return locks.setdefault(scope, asyncio.Lock())


async def async_clear_session(hass, scope="") -> None:
    """Erase the saved Mi Fitness sign-in. Call when its last cloud consumer is turned off or removed;
    an ordinary reload keeps it. Bluetooth bindings live in the scale's entry and are not touched."""
    epochs = hass.data.setdefault("smart_scale_session_generation", {})
    epochs[scope] = epochs.get(scope, 0) + 1
    async with _write_lock(hass, scope):
        await session_store(hass, scope).async_remove()


async def load_session(hass, scope=""):
    """The saved Mi Fitness session, or None before the first sign-in."""
    return await session_store(hass, scope).async_load()


async def renew_session(hass, session, scope="") -> bool:
    """Swap an expired Mi Fitness token for a fresh one with the saved passToken, in place.
    False when there is no passToken or Xiaomi no longer accepts it (sign in again)."""
    from urllib.error import URLError
    from .account import Login, LoginError
    if not session.get("pass_token"):
        return False
    epochs = hass.data.setdefault("smart_scale_session_generation", {})
    generation = epochs.get(scope, 0)
    try:
        fresh = await hass.async_add_executor_job(Login.refresh, session)
    except (LoginError, URLError, OSError, ValueError, KeyError, TypeError) as exc:
        _LOG.warning("Mi Fitness token renewal failed (%s); a new sign-in is needed", exc)
        return False
    async with _write_lock(hass, scope):
        if epochs.get(scope, 0) != generation or str(fresh["uid"]) != str(session["uid"]):
            return False
        session.update(fresh)
        await session_store(hass, scope).async_save(session)
    _LOG.info("Mi Fitness token renewed")
    return True


class FitnessClient:
    """Mi Fitness requests for one session. An expired token is renewed once and the request
    retried; when that fails, `on_signed_out` runs (start re-authentication)."""

    def __init__(self, hass, session: dict, on_signed_out: Callable[[], None], scope=""):
        self.scope = scope
        self.epochs = hass.data.setdefault("smart_scale_session_generation", {})
        self.generation = self.epochs.get(scope, 0)
        self.hass, self.session, self.on_signed_out = hass, session, on_signed_out
        self._renewing = asyncio.Lock()

    async def _renewed(self, sent_cookies) -> bool:
        async with self._renewing:
            if self.epochs.get(self.scope, 0) != self.generation:
                return False
            # Another request may have renewed it while this one waited.
            return self.session["cookies"] != sent_cookies or await renew_session(self.hass, self.session, self.scope)

    async def fetch(self, route, params, retry=True):
        sent = self.session["cookies"]
        try:
            return await self._fetch_once(route, params)
        except SessionExpired:
            if retry and await self._renewed(sent):
                return await self.fetch(route, params, retry=False)
            if self.epochs.get(self.scope, 0) == self.generation:
                self.on_signed_out()
            raise error("mi_fitness_signed_out") from None

    async def _fetch_once(self, route, params):
        form, key = request_form(self.session, route, params)
        async with async_get_clientsession(self.hass).post(
            URL, data=form, headers={"Cookie": self.session["cookies"]},
            allow_redirects=False, timeout=aiohttp.ClientTimeout(total=25),
        ) as response:
            rejected = response.status == 401
            if response.status == 403:
                try:
                    decode_response((await response.read()).strip(), key, route)
                except SessionExpired:
                    rejected = True
                except (ValueError, KeyError):
                    pass
            if rejected:
                raise SessionExpired("The Mi Fitness session expired")
            if response.status != 200:
                raise error("mi_fitness_http", status=response.status)
            return decode_response((await response.read()).strip(), key, route)
