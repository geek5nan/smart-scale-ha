"""Bluetooth bindings of the account's scales, read from Mi Fitness during setup."""
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import aiohttp

from .fitness import CloudReplyError, SessionExpired, URL, decode_response, request_form


def binding_device_id(row, expected_id):
    ids = [str(row.get(field) or "").strip() for field in ("did", "sid", "identifier")]
    candidates = [value for value in ids if value.isascii() and value.isdecimal()]
    if expected_id:
        return expected_id if expected_id in candidates else None
    return next(iter(candidates), None)


async def list_bound_devices(hass, session, model, expected_id="", valid=lambda item: True):
    """Owned devices of one model: {did: {device, uid, owner, mac, key}}. `valid` drops unusable bindings."""
    scales = {}
    seen_pages = set()
    page_size = 50
    for page in range(1, 101):
        form, key = request_form(session, "ble_binding", {"page": page, "pageSize": page_size, "status": 1})
        async with async_get_clientsession(hass).post(
            URL, data=form, headers={"Cookie": session["cookies"]}, allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as response:
            if response.status in (401, 403):
                raise SessionExpired("expired")
            response.raise_for_status()
            rows = decode_response(await response.read(), key, "ble_binding")
        signature = tuple(tuple(str(row.get(k) or "") for k in ("model", "did", "sid", "identifier"))
                          for row in rows)
        if signature in seen_pages:
            return scales
        seen_pages.add(signature)
        for row in rows:
            if row.get("model") != model or row.get("type") != 1:
                continue
            did = binding_device_id(row, expected_id)
            if not did:
                continue
            detail = row.get("detail") or {}
            item = {"device": did, "uid": str(session["uid"]), "owner": True,
                    "mac": detail.get("mac"), "key": detail.get("encryptKey") or detail.get("encrypt_key")}
            if not valid(item):
                continue
            scales[did] = item
        if len(rows) < page_size or expected_id in scales:
            return scales
    raise CloudReplyError("binding directory exceeded 100 full pages")
