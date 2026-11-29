"""Mi Fitness implementation of the panel's cloud account controls."""
from ...core.cloud_account import CloudAccount
from .session import async_clear_session, load_session

ACCOUNT = CloudAccount("xiaomi_mi_fitness", "mi_fitness_account_status", "mi_fitness_sign_out", "cloud_login")


def register_account(hass, entry, scope, on_signout):
    async def status(call):
        session = await load_session(hass, scope) or {}
        return {
            "signed_in": bool(session.get("cookies")),
            "account_suffix": str(session.get("uid") or "")[-4:],
            "can_renew": bool(session.get("pass_token") and session.get("device_id")),
        }

    async def logout(call):
        await async_clear_session(hass, scope)
        await on_signout()
        return {"signed_out": True}

    ACCOUNT.register(hass, entry, status, logout)
