"""Minimal Mi Fitness identity and optional profile hints for household onboarding."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .fitness import member_directory


def profile_defaults(row, zone):
    """Optional hints for a new local profile; a weight goal is never a reference weight."""
    profile = {}
    if str(row.get("sex")) in ("1", "2"):
        profile["male"] = str(row["sex"]) == "1"
    try:
        height = float(row["height"])
        if 50 <= height <= 250:
            profile["height_cm"] = height
    except (KeyError, ValueError, TypeError):
        pass
    try:
        birthday = datetime.fromtimestamp(int(row["birth"]) / 1000, ZoneInfo(zone)).date()
        if int(row["birth"]) != 0 and 1900 <= birthday.year <= datetime.now(ZoneInfo(zone)).year:
            profile.update(birth_year=birthday.year, birth_month=birthday.month)
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        pass
    return profile


def directory_entries(rows, uid, zone):
    by_account = {str(row.get("accountId")): row for row in rows}
    members = member_directory(rows, [], uid)
    result = []
    for person in members:
        account = person["account_ids"][0]
        owner = account == str(uid)
        result.append({"identity": f"{uid}:{'0' if owner else account}", "name": person["name"],
                       "owner": owner, "profile": profile_defaults(by_account[account], zone)})
    return result
