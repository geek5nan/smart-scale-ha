"""MS3001 config steps: the scale's Bluetooth key, its data sources, and Xiaomi sign-in."""
import time
import logging
import traceback
from pathlib import Path

import aiohttp
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .instance import device_suffix, suffix
from ... import i18n
from ...const import MODEL_XIAOMI, STORE_SESSION
from ...vendors.xiaomi.account import LoginError
from ...vendors.xiaomi.household_directory import directory_entries
from ...vendors.xiaomi.session import FitnessClient
from ...vendors.xiaomi.devices import list_bound_devices
from ...vendors.xiaomi.fitness import URL, CloudReplyError, SessionExpired, decode_response, request_form
from ...vendors.xiaomi.flow import XiaomiAccountFlow
from ...vendors.xiaomi.session import async_clear_session, load_session
from .config import BLE_ENABLED, CLOUD_ENABLED, UPLOAD, UPLOAD_SINCE, settings
from .binding import device_id, load_binding
from .ble_protocol.credentials import parse_credentials


_LOGGER = logging.getLogger(__name__)


MODEL = "yunmai.scales.ms3001"  # model name in the Mi Fitness binding list


def usable_binding(item):
    try:
        parse_credentials(item, item["device"])
    except ValueError:
        return False
    return True


async def list_bound_scales(hass, session, expected_id=""):
    return await list_bound_devices(hass, session, MODEL, expected_id, usable_binding)


class Ms3001Flow(XiaomiAccountFlow):
    """Mixed into the integration's ConfigFlow; sign-in steps come from the shared Xiaomi flow.

    Adding: get the scale's Bluetooth key (Xiaomi sign-in, or typed in), then choose data sources.
    Reconfiguring: a menu of the same pieces, each changing only what it names.
    """
    fetching_binding = False  # signing in only to read the scale's key from Mi Fitness
    login_candidate = None    # a sign-in made in this flow, kept only if Mi Fitness stays on
    read_directory_once = False
    sources = None            # {ble_enabled, cloud_enabled, upload_to_mi_fitness} once chosen
    expected_id = ""

    def _scope(self):
        if self.source == "reconfigure":
            return suffix(self._get_reconfigure_entry())
        if self.source == "reauth":
            return suffix(self._get_reauth_entry())
        did = device_id(self._data())
        return device_suffix(did) if did else ""

    def _already_added(self):
        return {device_id(e.data) for e in self._async_current_entries() if e.data.get("model", MODEL_XIAOMI) == MODEL_XIAOMI}

    def _previous(self):
        return settings(self._get_reconfigure_entry()) if self.source == "reconfigure" else {}

    def _data(self):
        return {**self._previous(), **getattr(self, "settings", {})}

    async def async_step_ms3001(self, user_input=None):
        return self.async_show_menu(step_id="ms3001", menu_options=["mi_account", "manual"])

    async def async_step_ms3001_reconfigure(self, user_input=None):
        return self.async_show_menu(step_id="reconfigure", menu_options=["sources", "update_binding", "cloud_login"])

    async def async_step_cloud_login(self, user_input=None):
        config = self._previous()
        self.fetching_binding = False
        self.sources = {BLE_ENABLED: bool(config.get(BLE_ENABLED)), CLOUD_ENABLED: True,
                        UPLOAD: bool(config.get(UPLOAD))}
        return await self.async_step_login_method()

    async def async_step_update_binding(self, user_input=None):
        return self.async_show_menu(step_id="update_binding", menu_options=["mi_account", "manual"])

    async def async_step_mi_account(self, user_input=None):
        self.fetching_binding = True
        self.expected_id = device_id(self._previous())
        session = await load_session(self.hass, self._scope())
        if session:
            return await self._discover_scales(session)
        return await self.async_step_login_method()

    async def async_step_manual(self, user_input=None):
        existing = device_id(self._previous())
        errors = {}
        if user_input is not None:
            did = user_input["device_id"].strip()
            item = {"device": did, "uid": user_input["uid"].strip(), "mac": user_input["mac"].strip(),
                    "key": user_input["key"].strip(), "owner": True}
            if not (did.isascii() and did.isdecimal()):
                errors["device_id"] = "missing_device_id"
            elif existing and did != existing:
                errors["device_id"] = "different_device"
            else:
                try:
                    parse_credentials(item, did)
                except ValueError:
                    errors["base"] = "invalid_binding"
                else:
                    self.settings = {"device_id": did, "binding": item}
                    return await self._binding_ready()
        did = vol.Required("device_id", default=existing) if existing else vol.Required("device_id")
        return self.async_show_form(step_id="manual", errors=errors, data_schema=vol.Schema({
            did: str,
            vol.Required("uid"): str,
            vol.Required("mac"): str,
            vol.Required("key"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        }))

    async def async_step_sources(self, user_input=None):
        previous = self._previous()
        errors = {}
        if user_input is not None:
            ble, cloud = user_input[BLE_ENABLED], user_input[CLOUD_ENABLED]
            if not (ble or cloud):
                errors["base"] = "no_source"
            else:
                self.read_directory_once = user_input.get("read_directory_once", False)
                self.sources = {BLE_ENABLED: ble, CLOUD_ENABLED: cloud, UPLOAD: user_input[UPLOAD] and cloud}
                data = self._data()
                usable = True
                try:
                    load_binding(self.hass, data)
                except (OSError, ValueError):
                    usable = False
                if (ble and not usable) or not device_id(data):
                    return await self.async_step_mi_account()  # no key yet: read it from Mi Fitness
                return await self._apply_sources()
        fresh = not previous
        return self.async_show_form(step_id="sources", errors=errors, data_schema=vol.Schema({
            vol.Required(BLE_ENABLED, default=True if fresh else bool(previous.get(BLE_ENABLED))): bool,
            vol.Required(CLOUD_ENABLED, default=True if fresh else bool(previous.get(CLOUD_ENABLED))): bool,
            vol.Required(UPLOAD, default=bool(previous.get(UPLOAD))): bool,
            vol.Optional("read_directory_once", default=False): bool,
        }))

    async def _binding_ready(self):
        """The scale and its key are known; adding asks for sources next, reconfiguring keeps them."""
        if self.source != "reconfigure":
            did = device_id(self._data())
            await self.async_set_unique_id(f"xiaomi:{did}")
            self._abort_if_unique_id_configured()
            if did in self._already_added():
                return self.async_abort(reason="already_configured")
        if self.sources is None:
            if self.source != "reconfigure":
                return await self.async_step_sources()
            previous = self._previous()
            self.sources = {BLE_ENABLED: True, CLOUD_ENABLED: bool(previous.get(CLOUD_ENABLED)),
                            UPLOAD: bool(previous.get(UPLOAD))}
        return await self._apply_sources()

    async def _apply_sources(self):
        if self.read_directory_once:
            session = self.login_candidate or await load_session(self.hass, self._scope())
            if not session:
                return await self.async_step_mi_account()
            client = FitnessClient(self.hass, session, lambda: None, self._scope())
            try:
                rows = await client.fetch("account/list", {"uid": int(session["uid"]), "did": device_id(self._data())}, retry=False)
                snapshot = directory_entries(rows, session["uid"], self.hass.config.time_zone)
            except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, HomeAssistantError):
                # Return to the same choices; a failed optional read must never block adding a scale.
                result = await self.async_step_sources()
                result["errors"] = {"base": "directory_read_failed"}
                return result
            self.settings = {**getattr(self, "settings", {}), "member_directory_snapshot": snapshot}
            self.read_directory_once = False
        if self.sources[CLOUD_ENABLED] and not self.login_candidate and not await load_session(self.hass, self._scope()):
            self.fetching_binding = False
            return await self.async_step_login_method()
        return await self._finish()

    async def _discover_scales(self, session):
        try:
            self.scales = await list_bound_scales(self.hass, session, self.expected_id)
        except SessionExpired:
            self.login_candidate = None
            return await self.async_step_login_method()
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            self.lookup_session = session
            reason = str(exc) if isinstance(exc, CloudReplyError) else type(exc).__name__
            if type(exc) is ValueError:
                frame = traceback.extract_tb(exc.__traceback__)[-1]
                reason = f"ValueError ({Path(frame.filename).name}:{frame.lineno}, {frame.name})"
            if isinstance(exc, aiohttp.ClientResponseError):
                reason = f"HTTP {exc.status}"
            # Exception messages can contain the original response or request details.
            _LOGGER.warning("Mi Fitness binding directory lookup failed (%s)", reason)
            return self.async_show_form(step_id="retry_directory", data_schema=vol.Schema({}),
                                        description_placeholders={"reason": reason})
        self.lookup_session = None
        self.login_candidate = session
        if not self.scales:
            return self.async_abort(reason="no_owned_scales")
        if self.source != "reconfigure":
            self.scales = {did: item for did, item in self.scales.items() if did not in self._already_added()}
            if not self.scales:
                return self.async_abort(reason="already_configured")
        if len(self.scales) == 1:
            return await self.async_step_choose_scale({"device_id": next(iter(self.scales))})
        return await self.async_step_choose_scale()

    async def async_step_retry_directory(self, user_input=None):
        return await self._discover_scales(self.lookup_session)

    async def async_step_choose_scale(self, user_input=None):
        if user_input is None:
            choices = {did: f"MS3001 · {item['mac']}" for did, item in self.scales.items()}
            return self.async_show_form(step_id="choose_scale", data_schema=vol.Schema({
                vol.Required("device_id"): vol.In(choices),
            }))
        did = user_input["device_id"]
        self.settings = {"device_id": did, "binding": self.scales[did]}
        self.scales = {}
        return await self._binding_ready()

    async def _finish(self):
        previous, sources = self._previous(), self.sources
        cloud, upload = sources[CLOUD_ENABLED], sources[UPLOAD] and sources[CLOUD_ENABLED]
        if cloud and self.login_candidate:
            store = Store(self.hass, 1, STORE_SESSION + self._scope(), private=True, atomic_writes=True)
            previous = await store.async_load() or {}
            await store.async_save({**previous, **self.login_candidate, "members": previous.get("members", [])})
        elif not cloud:
            # Bluetooth only: no sign-in is kept, including one saved while Mi Fitness was on.
            await async_clear_session(self.hass, self._scope())
        self.login_candidate = None
        options = {"model": MODEL_XIAOMI, CLOUD_ENABLED: cloud, BLE_ENABLED: sources[BLE_ENABLED], UPLOAD: upload,
                   # Turning uploads on covers weighings from then on, not the whole history.
                   UPLOAD_SINCE: (previous.get(UPLOAD_SINCE) if previous.get(UPLOAD) and upload
                                  else int(time.time() * 1000) if upload else None)}
        data = {**getattr(self, "settings", {}), **options}
        if self.source == "reconfigure":
            return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data_updates=data)
        return self.async_create_entry(description="scale_ready", title=f"{await i18n.async_text(self.hass, 'titles.xiaomi')} · {device_id(data)[-4:]}", data=data)

    async def async_step_reauth(self, entry_data):
        self.fetching_binding = False
        return await self.async_step_login_method()

    async def commit(self, candidate):
        store = Store(self.hass, 1, STORE_SESSION + self._scope(), private=True, atomic_writes=True)
        previous = await store.async_load() or {}
        if not self.fetching_binding and previous.get("uid") and str(previous["uid"]) != str(candidate["uid"]):
            raise LoginError("wrong_account")
        if self.fetching_binding:
            self.login_candidate = candidate
            return await self._discover_scales(candidate)
        reauth = self.source == "reauth"
        config = settings(self._get_reauth_entry()) if reauth else self._data()
        uid = (config.get("binding") or {}).get("uid")
        if uid and str(uid) != str(candidate["uid"]):
            raise LoginError("wrong_account")
        did = device_id(config)
        form, key = request_form(candidate, "account/list", {"uid": candidate["uid"], "did": did})
        async with async_get_clientsession(self.hass).post(URL, data=form, headers={"Cookie": candidate["cookies"]},
                allow_redirects=False, timeout=aiohttp.ClientTimeout(total=20)) as res:
            if res.status in (401, 403):
                raise LoginError("invalid_auth")
            if res.status != 200:
                raise LoginError("cannot_connect")
            decode_response((await res.read()).strip(), key, "account/list")
        await store.async_save({**previous, **candidate, "members": previous.get("members", [])})
        self.attempt = None
        if reauth:
            return self.async_update_reload_and_abort(self._get_reauth_entry())
        return await self._finish()
