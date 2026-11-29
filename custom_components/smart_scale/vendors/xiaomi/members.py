"""Explicit virtual-member edits, verified against the device's cloud directory."""
import asyncio
from datetime import date, datetime, time
import hashlib
import json
import math
from zoneinfo import ZoneInfo

from .fitness import MutationRejected

FIELDS = ("name", "icon", "sex", "height", "weightTarget", "birth")


def virtual(rows, uid):
    return [r for r in rows if str(r["accountId"]) != str(uid) and str(r.get("type")) == "2"]


def create_profile(data, zone):
    zone = ZoneInfo(zone)
    birthday = date.fromisoformat(data["birthday"])
    if not date(1900, 1, 1) <= birthday <= datetime.now(zone).date():
        raise ValueError("Check the birth date")
    if data["height"] <= 0 or not math.isfinite(data["target_kg"]) or data["target_kg"] <= 0:
        raise ValueError("Height and target weight must be above zero")
    return {"name": data["name"].strip(), "icon": "", "sex": data["sex"], "height": data["height"],
            "weightTarget": data["target_kg"], "birth": int(datetime.combine(birthday, time(), zone).timestamp()*1000)}


async def verified_directory(read, find, wait):
    for delay in (0, 1, 2):
        if delay:
            await wait(delay)
        rows = await read()
        account = find(rows)
        if account:
            return rows, account
    raise ValueError("Submitted but not yet confirmed in the Xiaomi directory; check again later with the same details")


async def rename_member(fetch, read, uid, account, expected_name, name, wait=asyncio.sleep):
    def target(rows):
        matches = [r for r in virtual(rows, uid) if str(r["accountId"]) == account]
        if len(matches) != 1:
            raise ValueError("The cloud no longer has a unique matching virtual member; refresh")
        return matches[0]

    rows = await read()
    original = target(rows)
    if original["name"] == name:
        return rows, account
    if original["name"] != expected_name:
        raise ValueError("The member was renamed elsewhere; refresh and check")
    profile = {k: original[k] for k in FIELDS}
    profile["name"] = name
    await fetch("account/update", {**profile, "accountId": account})

    def confirmed(rows):
        row = target(rows)
        if row["name"] == name:
            if any(row.get(k) != profile[k] for k in FIELDS if k != "name"):
                raise ValueError("The name was updated but other details differ from before; check them in the app")
            return account
        return None
    return await verified_directory(read, confirmed, wait)


async def create_member(fetch, read, uid, profile, receipts, persist, wait=asyncio.sleep):
    # Keep pending writes across restarts, including when the POST reply is lost.
    signature = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()
    rows = await read()
    receipt = receipts.get(signature)
    def matches(row):
        return all(row.get(k) == profile[k] for k in ("name", "sex", "height", "weightTarget", "birth"))
    if receipt is None:
        existing = [r for r in virtual(rows, uid) if matches(r)]
        if len(existing) == 1:
            return rows, str(existing[0]["accountId"])
        if existing:
            raise ValueError("Several members in the cloud have the same details; check them in the app")
        receipt = {"before": [str(r["accountId"]) for r in rows]}
        receipts[signature] = receipt
        await persist(receipts)
        try:
            result = await fetch("account/add", profile)
        except MutationRejected:
            del receipts[signature]
            await persist(receipts)
            raise
        if isinstance(result, dict) and result.get("accountId"):
            receipt["account"] = str(result["accountId"])
            await persist(receipts)

    def confirmed(rows):
        candidates = [str(r["accountId"]) for r in virtual(rows, uid) if matches(r)
                      and str(r["accountId"]) not in receipt["before"]]
        if "account" in receipt:
            candidates = [v for v in candidates if v == receipt["account"]]
        if len(candidates) > 1:
            raise ValueError("Reading back found several candidate members; the request was kept and not repeated")
        return candidates[0] if candidates else None
    result = await verified_directory(read, confirmed, wait)
    del receipts[signature]
    await persist(receipts)
    return result


async def remove_member(fetch, read, uid, account, expected_name, wait=asyncio.sleep):
    rows = await read()
    def matching(rows):
        return [r for r in virtual(rows, uid) if str(r["accountId"]) == account]
    targets = matching(rows)
    if len(targets) != 1 or targets[0]["name"] != expected_name:
        raise ValueError("The member identity or name changed; refresh and check")
    await fetch("account/remove", {"accountId": account})
    return await verified_directory(read, lambda rows: account if not matching(rows) else None, wait)
