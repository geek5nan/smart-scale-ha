"""Read device reports and the device-scoped Mi Fitness claim queue on demand."""
import base64
import hashlib
import json
import secrets
import time

from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
from cryptography.hazmat.primitives.ciphers import Cipher



PATH = "/app/v1/eco/api_proxy"
URL = "https://hlth.io.mi.com" + PATH


def b64(value):
    return base64.b64encode(value).decode("ascii")


def crypt(key, data):
    cipher = Cipher(ARC4(key), mode=None).encryptor()
    cipher.update(bytes(1024))
    return cipher.update(data) + cipher.finalize()


def request_form(session, route, params):
    api = "eco/scale/" + route if route in ("account/list", "account/add", "account/update", "account/remove") else "eco/scale/record/" + route
    if route == "ble_binding":
        api = "/bs/bind/devices"
    data = json.dumps({"eco_api": api, "params": json.dumps(params)})
    nonce = secrets.token_bytes(8) + (int(time.time()) // 60).to_bytes(4, "big")
    key = hashlib.sha256(base64.b64decode(session["ssecurity"], validate=True) + nonce).digest()

    def sign(fields):
        message = "&".join(["POST", PATH, *[k + "=" + v for k, v in fields.items()], b64(key)])
        return b64(hashlib.sha1(message.encode()).digest())

    form = {"data": data}
    form["rc4_hash__"] = sign(form)
    form = {k: b64(crypt(key, v.encode())) for k, v in form.items()}
    form["signature"] = sign(form)
    form["_nonce"] = b64(nonce)
    return form, key


class MutationRejected(ValueError):
    """The server explicitly rejected a mutation, before any positive acknowledgement."""


class CloudReplyError(ValueError):
    """Only fixed diagnostics and integer server codes, safe to display."""


def _code(value):
    return value if type(value) is int else "?"


class SessionExpired(ValueError):
    """The health service explicitly rejected the session."""


def check_auth(value):
    if isinstance(value, dict) and (value.get("code") in (401, "401")
            or str(value.get("message", "")).strip().lower() in
            ("auth err", "invalid token", "invalid servicetoken", "service token expired", "unauthorized")):
        raise SessionExpired("Mi Fitness needs a new sign-in")


def decode_response(data, key, route="pull"):
    if isinstance(data, str):
        data = data.encode()
    if data.lstrip().startswith(b"{"):
        check_auth(json.loads(data))
        raise CloudReplyError("unencrypted response")
    outer = json.loads(crypt(key, base64.b64decode(data.strip(), validate=True)))
    check_auth(outer)
    if outer.get("code") != 0:
        raise CloudReplyError(f"gateway code {_code(outer.get('code'))}")
    inner = json.loads(outer["result"]["resp"])
    check_auth(inner)
    if route == "ble_binding":
        page = inner.get("result")
        if inner.get("code") != 0 or not isinstance(page, dict) or not isinstance(page.get("list"), list):
            raise CloudReplyError(f"binding directory format / code {_code(inner.get('code'))}")
        return page["list"]
    if route == "account/list":
        if inner.get("code") != 0 or not isinstance(inner.get("result"), list):
            raise ValueError("Mi Fitness returned an invalid member directory")
        return inner["result"]
    if route in ("account/add", "account/update", "account/remove"):
        if inner.get("code") != 0:
            if type(inner.get("code")) is not int:
                raise ValueError("The Xiaomi member API gave an unclear write result")
            raise MutationRejected(f"Xiaomi rejected the member details, code {inner['code']}")
        return inner.get("data") or inner.get("result")
    if route in ("add", "deleteByDidAndCreateTime"):
        if inner.get("code") not in (0, 200):
            raise MutationRejected(f"Mi Fitness rejected {route}, code {inner.get('code')}")
        return inner.get("code")
    if inner.get("code") != 200 or not isinstance(inner.get("data"), list):
        raise ValueError("Mi Fitness returned an invalid report page")
    return inner["data"]


def member_directory(rows, imported, uid):
    """Preserve existing HA person keys and derive new keys solely from accountId."""
    aliases = {}
    for person in imported:
        for value in person.get("account_ids", []):
            account = str(value)
            if account in aliases and aliases[account] != person["id"]:
                raise ValueError("The imported member mapping has conflicts")
            aliases[account] = person["id"]

    people = []
    seen_accounts = set()
    seen_ids = set()
    for row in rows:
        account = str(row.get("accountId", ""))
        owner = account == str(uid)
        if not owner and str(row.get("type")) != "2":
            continue
        if not account.isascii() or not account.isdecimal() or int(account) <= 0:
            raise ValueError("A cloud member has no valid accountId")
        name = str(row.get("name") or "").strip()  # the owner without a nickname is labelled by the panel
        if not name and not owner:
            raise ValueError("A cloud virtual member has no name")
        person_id = aliases.get(account) or "mi_" + hashlib.sha256(account.encode()).hexdigest()[:24]
        if account in seen_accounts or person_id in seen_ids:
            raise ValueError("A cloud member identity is not unique")
        seen_accounts.add(account)
        seen_ids.add(person_id)
        people.append({"id": person_id, "name": name, "account_ids": [account]})
    return people


async def pending_rows(fetch, device_id):
    seen = {}
    page = 1
    while True:
        rows = await fetch("claimList", {"did": device_id, "page": page, "pageSize": 60})
        previous_count = len(seen)
        for row in rows:
            row_id = row.get("id")
            if row_id is None:
                raise ValueError("An unclaimed record has no ID")
            key = str(row_id)
            if key in seen and seen[key] != row:
                raise ValueError("The unclaimed list changed; refresh")
            seen[key] = row
        if len(rows) < 60:
            break
        if previous_count == len(seen) or page >= 100:
            raise ValueError("The unclaimed list paging is incomplete")
        page += 1
    return list(seen.values())
