"""MS3001 weighings for the household timeline.

Who stood on the scale is the scale's own member identity: the Xiaomi account
it is bound to and a virtual member of that account (0 for the account
holder). Bluetooth reports and Mi Fitness records carry the same identity, so
a household member is linked to an identity and needs no cloud to be found.
With Mi Fitness enabled the identities get their Mi Fitness names.

A weighing the scale did not attribute is pending until it is assigned here.
Home Assistant keeps the owner itself (its choice wins over the scale's and
Mi Fitness's) and computes the composition for that member from the twelve
impedances (see composition.py). With Mi Fitness enabled the weighing is also
claimed there, so the app stays in step when it can.
"""
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.util import dt

from ...core.entry_actions import available
from .instance import suffix
from ... import i18n
from ...const import DOMAIN
from ...errors import error
from ...core import people as people_mod

from .config import BLE_ENABLED, CLOUD_ENABLED, CLOUD_STATUS, UPLOAD, settings
from .directory import ACTION as DIRECTORY_ACTION
from . import composition
from .ble_history import history_rows, positive_id
from .history import DOMAIN as HISTORY
from .model import PENDING

SOURCE = "ms3001"
PREFIX = SOURCE + ":"
CLAIM_WINDOW_MS = 60_000  # a Bluetooth report and its cloud copy carry slightly different times

# Household metric: (key in the MIoT/claim report, key in the Bluetooth and cloud reports)
FIELDS = {
    "bmi": ("bmi", "bmi"),
    "body_fat": ("body_fat_rate", "bodyFatRate"),
    "fat_mass": ("fat_mass", "fatMass"),
    "body_water": ("moisture_rate", "moistureRate"),
    "basal_metabolism": ("basal_metabolism", "basalMetabolism"),
    "muscle_mass": ("muscle_mass", "muscleMass"),
    "bone_mass": ("bone_mass", "boneMass"),
    "visceral_fat": ("visceral_fat", "visceralFat"),
}


def _positive(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def metrics(row: dict, detail: dict) -> dict:
    """The scale's own figures for the member it identified."""
    report = detail.get("Report") or {}
    bluetooth = (detail.get("Bluetooth") or {}).get("decoded") or {}
    reports = (report, bluetooth.get("metrics") or {}, detail.get("NativeReport") or {})
    result = {"weight": row["weight"]}
    for key, (snake, camel) in FIELDS.items():
        found = [_positive(report.get(snake))] + [_positive(r.get(camel)) for r in reports[1:]]
        if key == "body_fat":
            found += [_positive(row.get("fat")), _positive(bluetooth.get("body_fat_percent"))]
        if (value := next((v for v in found if v is not None), None)) is not None:
            result[key] = value
    heart = next((v for v in (_positive(report.get("bpm")), _positive(row.get("pulse")),
                              _positive(bluetooth.get("heart_rate_bpm"))) if v is not None), None)
    if heart is not None:
        result["heart_rate"] = heart
    if "fat_mass" in result:
        result["lean_mass"] = round(row["weight"] - result["fat_mass"], 1)
    if "body_fat" in result:
        result["method"] = "ms3001"
    return result


def find(hass, key: str, scope="") -> tuple[str, dict] | tuple[None, None]:
    """(canonical key, record) for a weighing key, including a key merged into another weighing."""
    for canonical, record in rows(hass, scope):
        if canonical == key or key in record.get("detail", {}).get("Aliases", ()):
            return canonical, record
    return None, None


def rows(hass, scope="") -> list[tuple[str, dict]]:
    runtime = hass.data.get(HISTORY + scope)
    if not runtime:
        return []
    archive = runtime["archive"]
    return history_rows(archive) if archive.get("bluetooth") else list(archive["records"].items())


# ---- identities ----------------------------------------------------------------------------

def identity(uid, account) -> str | None:
    """"<account uid>:<virtual member>", the virtual member being 0 for the account holder."""
    uid = positive_id(uid)
    if not uid or account is None:
        return None
    account = str(account)
    if account in ("0", uid):
        return f"{uid}:0"
    return f"{uid}:{account}" if positive_id(account) else None


def label(hass, ident: str) -> str:
    """An identity on the scale without a Mi Fitness name: the ending of its account id."""
    uid, account = ident.split(":")
    return i18n.text(hass, "identity_owner", uid[-4:]) if account == "0" else i18n.text(hass, "identity_member", account[-4:])


def directory(hass, scope="") -> tuple[dict[str, str], dict[str, str]]:
    """From the Mi Fitness member list: ({Mi Fitness person id: identity}, {identity: name})."""
    runtime = hass.data.get(HISTORY + scope) or {}
    archive = runtime.get("archive", {})
    lists = dict(archive.get("ble_directories", {}))
    current = hass.data.get("ms3001_reconcile" + scope, {}).get("directory")
    if current and runtime.get("owner_uid"):
        lists[str(runtime["owner_uid"])] = current
    persons, names = {}, {}
    for uid, people in lists.items():
        for person in people:
            for account in person.get("account_ids", []):
                if (ident := identity(uid, account)) is not None:
                    persons[person["id"]] = ident
                    names[ident] = person["name"]
    return persons, names


def record_identity(record: dict, persons: dict[str, str]) -> str | None:
    """The member the scale (or Mi Fitness) attributed this weighing to, if any."""
    detail = record.get("detail", {})
    bluetooth = (detail.get("Bluetooth") or {}).get("decoded") or {}
    measured = (bluetooth.get("body_fat_percent") or 0) > 0 or any(
        v > 0 for group in ("low_frequency", "high_frequency") for v in (bluetooth.get(group) or {}).values())
    if measured and (ident := identity(bluetooth.get("owner_uid"), bluetooth.get("virtual_id"))):
        return ident
    uploaded = (detail.get("Bluetooth") or {}).get("uploaded") or {}
    if (ident := identity(uploaded.get("uid"), uploaded.get("account"))):
        return ident  # uploaded to Mi Fitness as this member from the panel
    native = detail.get("NativeReport") or {}
    if (ident := identity(native.get("userId"), native.get("accountId"))):
        return ident
    person = record["row"].get("person")
    return persons.get(person) if person not in (None, PENDING) else None


# ---- timeline source -----------------------------------------------------------------------

def claimable(hass, entry_id=None) -> bool:
    """Mi Fitness is enabled, so a weighing assigned here is claimed there too."""
    return available(hass, "claim_member", entry_id)


def _assignments(hass) -> dict[str, str]:
    store = hass.data.get(DOMAIN, {}).get("measurements")
    return store.assignments if store else {}


def _for_member(person: dict, row: dict, detail: dict):
    """(metrics, parameters) computed for a member Home Assistant assigned the weighing to."""
    day = (dt.parse_datetime(row["time"]) or dt.now()).date()
    return composition.for_person(bool(person.get("male")), people_mod.age(person, day), float(person["height_cm"]),
                                  row["weight"], composition.impedances(detail))


def _resolve(hass, people, key, record, persons, link, assigned, scope=""):
    """(member id, how): how is "scale" (its identity is linked), "ha" (assigned here) or None."""
    # An assignment made on a key since merged into this weighing still counts.
    for alias in (key, *record.get("detail", {}).get("Aliases", ())):
        member = assigned.get((SOURCE + scope + ":") + alias)
        if member and people.get(member):
            return member, "ha"
    ident = record_identity(record, persons)
    member = link.get(ident) if ident else None
    return (member, "scale") if member and people.get(member) else (None, None)


def provider(hass, scope=""):
    def weighings(people):
        persons, names = directory(hass, scope)
        link, assigned = people.linked("xiaomi_mi_fitness"), _assignments(hass)
        result = []
        for key, record in rows(hass, scope):
            row, detail = record["row"], record.get("detail", {})
            ident = record_identity(record, persons)
            member, how = _resolve(hass, people, key, record, persons, link, assigned, scope)
            person = people.get(member)
            pending = member is None and ident is None
            if how == "ha":
                values, _ = _for_member(person, row, detail)
            elif pending:
                values = {"weight": row["weight"]}  # the scale's figures used nobody's profile
            else:
                values = metrics(row, detail)
            result.append({
                "id": (SOURCE + scope + ":") + key, "source": SOURCE + scope, "scale": SOURCE + scope,
                "measured_at": row["time"], "weight_kg": row["weight"],
                "person": member,
                # A scale member no household member is linked to keeps its own name.
                "person_name": person["name"] if person else (names.get(ident) or label(hass, ident) if ident else None),
                "pending": pending,
                "reassignable": True,  # Home Assistant decides owners, with or without Mi Fitness
                "ms3001_identity": ident,
                "quality": "ok" if "body_fat" in values else "missing",
                "metrics": values,
            })
        return result
    return weighings


def details(hass, weighing_id: str, scope="") -> dict:
    """Every number for one weighing: the scale's report, or what was computed for the member HA chose."""
    key = weighing_id.removeprefix(SOURCE + scope + ":")
    key, record = find(hass, key, scope)
    if record is None:
        return {}
    detail = record.get("detail", {})
    people = hass.data.get(DOMAIN, {}).get("people")
    member = _assignments(hass).get(weighing_id)
    person = people.get(member) if people and member else None
    values = composition.impedances(detail)
    impedance = dict(zip(composition.IMPEDANCE, values)) if values else {}
    if person is not None:
        _, parameters = _for_member(person, record["row"], detail)
        return {"parameters": {**parameters, **impedance}, "report_source": "v432" if parameters else None}
    bluetooth = (detail.get("Bluetooth") or {}).get("decoded") or {}
    from .cloud_sync import parameters as cloud_parameters
    parameters = cloud_parameters(detail.get("NativeReport") or {})
    parameters.update({_snake(k): v for k, v in (bluetooth.get("metrics") or {}).items()})
    parameters.update(detail.get("Report") or {})
    if bluetooth.get("heart_rate_bpm"):
        parameters.setdefault("bpm", bluetooth["heart_rate_bpm"])
    for name, value in impedance.items():
        parameters.setdefault(name, value)
    return {"parameters": {k: v for k, v in parameters.items()
                           if isinstance(v, (int, float)) and not isinstance(v, bool)},
            "report_source": detail.get("ReportSource") or ("bluetooth" if bluetooth else None)}


def _snake(name: str) -> str:
    return "".join("_" + c.lower() if c.isupper() else c for c in name)


def connection(hass, entry_id: str) -> dict:
    """For the panel's settings: which sources are on, the Mi Fitness account in use, the last sync, and
    whether Home Assistant is waiting for a new sign-in (a re-authentication flow is open)."""
    entry = hass.config_entries.async_get_entry(entry_id)
    config = settings(entry) if entry else {}
    cloud = hass.data.get(CLOUD_STATUS + (suffix(entry) if entry else "")) or {}
    reauth = bool(entry and any(entry.async_get_active_flows(hass, {SOURCE_REAUTH})))
    return {"ble_enabled": bool(config.get(BLE_ENABLED)),
            "cloud": {"enabled": bool(config.get(CLOUD_ENABLED)), "upload": bool(config.get(UPLOAD)),
                      "account": cloud.get("account"), "last_sync": cloud.get("last_sync"),
                      "directory_saved": bool(config.get("member_directory_snapshot")),
                      "error": cloud.get("error"), "reauth": reauth}}


def info(hass, entry_id: str) -> dict:
    """For the panel: the scale members to link to, and whether pending weighings are claimed in Mi Fitness."""
    entry = hass.config_entries.async_get_entry(entry_id)
    scope = suffix(entry) if entry else ""
    persons, names = directory(hass, scope)
    choices = {ident: name or label(hass, ident) for ident, name in names.items()}
    for _, record in rows(hass, scope):
        if (ident := record_identity(record, persons)) and ident not in choices:
            choices[ident] = label(hass, ident)
    from ...vendors.xiaomi.account_settings import ACCOUNT
    return {"account_settings": ACCOUNT.describe(),
            "label": entry.title if entry and scope else "Xiaomi 8-electrode", "identity_provider": "xiaomi_mi_fitness",
            "config_entry_id": entry_id,
            "directory_action": DIRECTORY_ACTION if available(hass, DIRECTORY_ACTION, entry_id) else None, "link_choices": choices,
            "unnamed_identities": [ident for ident in choices if not names.get(ident)], "claim": claimable(hass, entry_id),
            **connection(hass, entry_id)}


async def claim(hass, call, weighing_id: str, person_id, member: dict | None, *, scope="", entry_id=None):
    """Give a weighing an owner. Home Assistant decides: the assignment is stored here at once and wins
    over the scale's or Mi Fitness's attribution, so a weighing Mi Fitness cannot place never gets stuck.
    With Mi Fitness enabled, a weighing nobody owns there yet is also given to the member there, in the
    background (see _sync_to_mi_fitness); failing that only leaves Mi Fitness behind."""
    key = weighing_id.removeprefix(SOURCE + scope + ":")
    key, record = find(hass, key, scope)
    if record is None:
        raise error("weighing_not_found")
    store = hass.data[DOMAIN]["measurements"]
    # Stored under the weighing's own ID; an older one under a key merged into it would otherwise win.
    for alias in record.get("detail", {}).get("Aliases", ()):
        if (SOURCE + scope + ":") + alias in store.assignments:
            await store.async_assign_external((SOURCE + scope + ":") + alias, None)
    await store.async_assign_external((SOURCE + scope + ":") + key, person_id)
    persons, _ = directory(hass, scope)
    if member is None or not claimable(hass, entry_id) or record_identity(record, persons):
        return None  # Mi Fitness already has an owner for it (or is off): only HA's view changes
    hass.async_create_background_task(
        _sync_to_mi_fitness(hass, call.context, key, record, member, persons, entry_id), f"{DOMAIN} MS3001 claim {key}")
    return None


async def _sync_to_mi_fitness(hass, context, key, record, member, persons, entry_id):
    """Claim the weighing in Mi Fitness for the member (or upload it, if only HA read it). Best effort."""
    target = {"entry_id": entry_id} if entry_id else {}
    try:
        identity_link = people_mod.identity_links(member).get("xiaomi_mi_fitness")
        if not identity_link:
            raise error("member_not_linked", name=member["name"])
        mi_person = next((pid for pid, ident in persons.items() if ident == identity_link), None)
        if mi_person is None:
            raise error("member_not_in_mi_fitness", name=member["name"])
        detail = record.get("detail", {})
        if "Bluetooth" in detail and not detail.get("NativeReport") and not detail.get("PendingClaim"):
            # Read over Bluetooth, so Mi Fitness never got it: there is nothing to claim, only to upload.
            if not available(hass, "upload_weighing", entry_id):
                return  # uploading is off: the user keeps this weighing out of Mi Fitness
            await hass.services.async_call(DOMAIN, "upload_weighing", {**target, "measured_ms": int(key), "person_id": mi_person},
                                           blocking=True, context=context, return_response=True)
            return
        listed = await hass.services.async_call(DOMAIN, "list_claims", target, blocking=True,
                                                context=context, return_response=True)
        stamp = int(key)
        candidates = [r for r in listed.get("rows", [])
                      if abs(int(r["measured_ms"]) - stamp) <= CLAIM_WINDOW_MS and r["weight"] == record["row"]["weight"]]
        if len(candidates) != 1:
            raise error("no_unique_pending")
        row = candidates[0]
        await hass.services.async_call(
            DOMAIN, "claim_member",
            {**target, "measured_ms": int(row["measured_ms"]), "claim_id": row["id"], "person_id": mi_person, "weight": row["weight"]},
            blocking=True, context=context, return_response=True)
    except Exception as err:  # noqa: BLE001 - reported to the user; the assignment in HA stands
        from homeassistant.components import persistent_notification
        when = record["row"]["time"][:16].replace("T", " ")
        persistent_notification.async_create(
            hass, i18n.text(hass, "claim_failed", when, record["row"]["weight"], member["name"], err),
            title=i18n.text(hass, "claim_failed_title"), notification_id=f"{DOMAIN}_ms3001_claim_{key}")
