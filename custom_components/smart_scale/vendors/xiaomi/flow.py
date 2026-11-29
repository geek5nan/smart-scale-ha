"""Xiaomi Account sign-in steps for a scale's config flow.

The scale's flow mixes this in and implements `commit(session)`, which
receives a signed-in Mi Fitness session and decides what comes next.
"""
import asyncio
from urllib.error import URLError

import aiohttp
import voluptuous as vol
from homeassistant.core import callback
from homeassistant.helpers import selector

from .account import Login, LoginError


class XiaomiAccountFlow:
    attempt = None
    qr_task = None
    qr_image = None
    qr_error = None

    async def commit(self, candidate):
        raise NotImplementedError

    async def async_step_login_method(self, user_input=None):
        return self.async_show_menu(step_id="login_method", menu_options=["qr", "login"])

    async def async_step_qr(self, user_input=None):
        """Show a login code and wait; the flow moves on by itself once Xiaomi Home confirms it."""
        if self.qr_task is None:
            try:
                self.attempt = await self.hass.async_add_executor_job(Login)
                self.qr_image = await self.hass.async_add_executor_job(self.attempt.start_qr)
            except (LoginError, URLError, OSError, KeyError, ValueError, TypeError):
                self.attempt = None
                return self.async_abort(reason="qr_unavailable")
            attempt = self.attempt

            async def wait():
                return await self.hass.async_add_executor_job(attempt.wait_qr)
            self.qr_task = self.hass.async_create_task(wait(), "Xiaomi QR sign-in")
        if not self.qr_task.done():
            return self.async_show_progress(
                step_id="qr", progress_action="qr_scan", progress_task=self.qr_task,
                description_placeholders={"image": self.qr_image, "link": self.attempt.login_url})
        return self.async_show_progress_done(next_step_id="qr_done")

    async def async_step_qr_done(self, user_input=None):
        task, self.qr_task = self.qr_task, None
        try:
            return await self.commit(task.result())
        except LoginError as exc:
            self.qr_error = str(exc)
        except (URLError, OSError, aiohttp.ClientError, asyncio.TimeoutError):
            self.qr_error = "cannot_connect"
        except (KeyError, ValueError, TypeError):
            self.qr_error = "invalid_reply"
        return await self.async_step_qr_retry()

    async def async_step_qr_retry(self, user_input=None):
        if user_input is not None:
            if user_input.get("use_password"):
                self.attempt = None
                return await self.async_step_login()
            return await self.async_step_qr()
        return self.async_show_form(step_id="qr_retry", errors={"base": self.qr_error or "qr_expired"},
                                    data_schema=vol.Schema({vol.Optional("use_password", default=False): bool}))

    @callback
    def async_remove(self):
        """The dialog was closed: stop waiting for a scan."""
        if self.attempt is not None:
            self.attempt.cancel()

    async def async_step_login(self, user_input=None):
        error = {}
        if user_input is not None:
            self.attempt = await self.hass.async_add_executor_job(Login)
            try:
                candidate = await self.hass.async_add_executor_job(self.attempt.start,
                    user_input["username"], user_input["password"])
                if candidate is None:
                    return await self.async_step_sms()
                return await self.commit(candidate)
            except LoginError as exc:
                error["base"] = str(exc)
            except (URLError, OSError, aiohttp.ClientError, asyncio.TimeoutError):
                error["base"] = "cannot_connect"
            except (ValueError, KeyError, TypeError):
                error["base"] = "invalid_reply"
        return self.async_show_form(step_id="login", data_schema=vol.Schema({
            vol.Required("username"):str,
            vol.Required("password"):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        }), errors=error)

    async def async_step_sms(self, user_input=None):
        error = {}
        if user_input is not None:
            try:
                candidate = await self.hass.async_add_executor_job(self.attempt.sms, user_input["code"].strip())
                return await self.commit(candidate)
            except LoginError as exc:
                if str(exc) == "expired_challenge":
                    self.attempt = None
                    return await self.async_step_login()
                error["base"] = str(exc)
            except (URLError, OSError, aiohttp.ClientError, asyncio.TimeoutError):
                error["base"] = "cannot_connect"
            except (ValueError, KeyError, TypeError):
                error["base"] = "invalid_reply"
        return self.async_show_form(step_id="sms", data_schema=vol.Schema({vol.Required("code"):str}), errors=error)
