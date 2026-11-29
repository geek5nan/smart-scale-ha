"""Weighings Home Assistant missed, read back from Mi Fitness.

While the phone app holds the scale's Bluetooth connection the scale does not
advertise, so Home Assistant misses that weighing; the app uploads it to Mi
Fitness instead. With Mi Fitness enabled, its device records are merged into
the archive here.

The same weighing reaches Home Assistant and Mi Fitness with different times
(the app's upload can be minutes later) and even different heart rates, so a
Bluetooth observation and a Mi Fitness record are the same weighing when their
twelve impedances and weight agree. Weight alone is weak evidence: it pairs a
weight-only record with a Bluetooth observation within ten minutes only when
each is the other's sole candidate. Distinct Mi Fitness record IDs are always
distinct weighings. Pairing works in either arrival order and is stored, so it
survives reloads: a cloud record arriving after its Bluetooth twin is kept on
the observation (`cloud_id`, `cloud_report`), and an observation arriving after
its cloud record points at it (`paired`). Mi Fitness's own pending queue is
merged too, as pending weighings.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from . import composition
from .model import PENDING

SYNC_DAYS = 30          # first sync reaches this far back
OVERLAP_DAYS = 2        # later syncs re-read this much before the last one; uploads arrive late
WEIGHT_ONLY_WINDOW_MS = 10 * 60_000
PAGE_SIZE = 50
MAX_PAGES = 20
IDENTITY_FIELDS = {"id", "deviceId", "userId", "accountId", "createTime", "updateTime", "dataVersion",
                   "fromSource", "sn", "model"}


def _signature(weight, values):
    return (round(float(weight), 1), *values) if values else None


def _kg(value) -> float:
    return round(float(value), 1)


def _unpaired(observation) -> bool:
    return not observation.get("cloud_id") and not observation.get("paired")


def _cloud_impedances(row) -> list[int] | None:
    return [int(row[k]) for k in composition.IMPEDANCE] if all(row.get(k) for k in composition.IMPEDANCE) else None


def _weight_only_records(archive) -> dict[str, float]:
    """Mi Fitness records without impedance that no Bluetooth observation points at: key -> kg."""
    taken = {o.get("paired") for o in archive.get("bluetooth", {}).values()}
    return {key: _kg(record["row"]["weight"]) for key, record in archive["records"].items()
            if key not in taken and composition.impedances(record.get("detail", {})) is None
            and ("NativeReport" in record.get("detail", {}) or "PendingClaim" in record.get("detail", {}))}


def _near(a_ms, b_ms) -> bool:
    return abs(int(a_ms) - int(b_ms)) <= WEIGHT_ONLY_WINDOW_MS


def correlate(archive) -> bool:
    """Point Bluetooth observations at the Mi Fitness record of the same weighing that arrived first.
    Idempotent; run after every change so existing archives are corrected too."""
    observations, changed = archive.get("bluetooth", {}), False
    if not observations:
        return False
    full: dict[tuple, list[str]] = {}
    for key, record in archive["records"].items():
        detail = record.get("detail", {})
        if "NativeReport" in detail or "PendingClaim" in detail:
            if (sig := _signature(record["row"]["weight"], composition.impedances(detail))):
                full.setdefault(sig, []).append(key)
    taken = {o.get("paired") for o in observations.values()}
    light = _weight_only_records(archive)
    for key, observation in observations.items():
        if not _unpaired(observation):
            continue
        sig = _signature(observation["weight"], composition.impedances({"Bluetooth": observation}))
        if sig:
            matches = [k for k in full.get(sig, []) if k not in taken]
            twins = [o for o in observations.values() if o is not observation and _unpaired(o)
                     and _signature(o["weight"], composition.impedances({"Bluetooth": o})) == sig]
        else:
            kg = _kg(observation["weight"])
            matches = [k for k, w in light.items() if w == kg and _near(k, key)]
            twins = [o for k2, o in observations.items() if o is not observation and _unpaired(o)
                     and composition.impedances({"Bluetooth": o}) is None and _kg(o["weight"]) == kg
                     and any(_near(k2, m) for m in matches)]
        if len(matches) == 1 and not twins:
            observation["paired"] = matches[0]
            taken.add(matches[0])
            light.pop(matches[0], None)
            changed = True
    return changed


def known(archive):
    """(impedance signatures -> Bluetooth key or None, [(weight, ms)]) of everything the archive holds."""
    signatures, weights = {}, []
    for key, observation in archive.get("bluetooth", {}).items():
        if (sig := _signature(observation["weight"], composition.impedances({"Bluetooth": observation}))):
            signatures[sig] = key
        weights.append((round(float(observation["weight"]), 1), int(key)))
    for key, record in archive["records"].items():
        if (sig := _signature(record["row"]["weight"], composition.impedances(record.get("detail", {})))):
            signatures.setdefault(sig, None)
        weights.append((round(float(record["row"]["weight"]), 1), int(key)))
    return signatures, weights


def _row(row, person, name, zone):
    time = datetime.fromtimestamp(row["createTime"] / 1000, ZoneInfo(zone)).isoformat()
    fat = row.get("bodyFatRate") or None
    return {"time": time, "weight": float(row["weight"]), "person": person, "name": name,
            "fat": fat, "pulse": row.get("heartRate") or None, "can_check": False}


def merge(archive, rows, directory, zone) -> int:
    """Add or update Mi Fitness records (pending ones carry `_pending`); returns how many changed."""
    accounts = {str(account): person for person in directory for account in person.get("account_ids", [])}
    signatures, _ = known(archive)
    observations = archive.get("bluetooth", {})
    by_cloud_id = {str(o["cloud_id"]): o for o in observations.values() if o.get("cloud_id") is not None}
    # Weight-only rows in this batch, so a Bluetooth lock pairs only with a unique one.
    batch_light = [(_kg(r["weight"]), int(r["createTime"])) for r in rows
                   if r.get("weight") and _cloud_impedances(r) is None]
    changed = 0
    for row in rows:
        stamp, pending = int(row["createTime"]), bool(row.get("_pending"))
        if not row.get("weight"):
            continue
        cloud = {k: v for k, v in row.items() if k != "_pending"}
        person = None if pending else accounts.get(str(row.get("accountId")))
        pid, name = (person["id"], person["name"]) if person else (PENDING, "Pending")
        twin = by_cloud_id.get(str(row.get("id"))) if row.get("id") is not None else None
        if twin is not None and not pending:
            # Delivered again; keep the latest copy of the report on its Bluetooth observation.
            if twin.get("cloud_report") != cloud:
                twin["cloud_report"] = cloud
                changed += 1
            continue
        existing = archive["records"].get(str(stamp))
        if existing is not None:
            # Seen before: Mi Fitness may have attributed it since (a claim, or the app).
            detail = existing.setdefault("detail", {})
            report_key = "PendingClaim" if pending else "NativeReport"
            updated = detail.get(report_key) != cloud or (not pending and existing["row"]["person"] == PENDING and person)
            if updated:
                detail[report_key] = cloud
                if not pending and person:
                    existing["row"].update(person=pid, name=name)
                changed += 1
            continue
        signature = _signature(row["weight"], _cloud_impedances(row))
        if signature in signatures:
            # The phone app (or an upload of ours) already holds this Bluetooth weighing: never upload it,
            # and keep Mi Fitness's report on the observation.
            ble = observations.get(signatures[signature] or "")
            if ble is not None and not pending and (ble.get("cloud_id") != row.get("id") or ble.get("cloud_report") != cloud):
                ble["cloud_id"], ble["cloud_report"] = row.get("id"), cloud
                by_cloud_id[str(row.get("id"))] = ble
                changed += 1
            continue
        if signature is None and not pending:
            kg = _kg(row["weight"])
            candidates = [k for k, o in observations.items() if _unpaired(o) and _kg(o["weight"]) == kg and _near(k, stamp)
                          and composition.impedances({"Bluetooth": o}) is None]
            rivals = [ms for w, ms in batch_light if w == kg and ms != stamp and any(_near(ms, k) for k in candidates)]
            rivals += [k for k, w in _weight_only_records(archive).items() if w == kg and any(_near(k, c) for c in candidates)]
            if len(candidates) == 1 and not rivals:
                ble = observations[candidates[0]]
                ble["cloud_id"], ble["cloud_report"] = row.get("id"), cloud
                by_cloud_id[str(row.get("id"))] = ble
                changed += 1
                continue
        record_row = _row(row, pid, name, zone)
        archive["records"][str(stamp)] = {"row": record_row, "detail": {
            "Date": record_row["time"], "ReportSource": "cloud",
            "PendingClaim" if pending else "NativeReport": cloud}}
        if person:
            archive["profiles"].setdefault(pid, name)
        archive["profiles"].setdefault(PENDING, "Pending")
        if signature:
            signatures.setdefault(signature, None)
        changed += 1
    return changed


UPLOAD_DAYS = 7  # Bluetooth weighings older than this are not uploaded


def upload_candidates(archive, since_ms):
    """Bluetooth reports Mi Fitness has not got: (key, observation), oldest first. Weight-only locks are
    skipped; whether the scale identified someone is decided by the caller."""
    result = []
    for key, observation in sorted(archive.get("bluetooth", {}).items(), key=lambda item: int(item[0])):
        if (observation.get("kind") != "report" or int(key) < since_ms or not _unpaired(observation)
                or observation.get("uploaded") or not composition.impedances({"Bluetooth": observation})):
            continue
        result.append((key, observation))
    return result


def upload_source(key, observation) -> dict:
    """A Bluetooth report in the shape claims.upload_record expects."""
    decoded = observation.get("decoded") or {}
    source = {"createTime": int(key), "weight": float(observation["weight"]),
              "heartRate": int(decoded.get("heart_rate_bpm") or 0)}
    source.update(zip(composition.IMPEDANCE, composition.impedances({"Bluetooth": observation})))
    return source


def device_serial(rows, device_id) -> str | None:
    """The scale's serial from records it uploaded itself; the app's uploads carry "0"."""
    return next((str(r["sn"]) for r in rows if str(r.get("deviceId")) == str(device_id)
                 and r.get("sn") not in (None, "", "0", 0)), None)


def parameters(native: dict) -> dict:
    """A Mi Fitness record's figures under the report's snake_case names."""
    def snake(name):
        return "".join("_" + c.lower() if c.isupper() else c for c in name)
    return {snake(k): v for k, v in native.items()
            if k not in IDENTITY_FIELDS and isinstance(v, (int, float)) and not isinstance(v, bool)}


async def read(fetch, uid, device_id, since_ms, now_ms):
    """Device records newer than `since_ms`, newest first, paging back by creation time."""
    rows, cursor = [], now_ms
    for _ in range(MAX_PAGES):
        page = await fetch("pull", {"uid": int(uid), "did": device_id, "pageSize": PAGE_SIZE, "createTime": cursor})
        rows += [r for r in page if r.get("createTime", 0) >= since_ms]
        if len(page) < PAGE_SIZE or not page:
            break
        oldest = min(r["createTime"] for r in page)
        if oldest < since_ms or oldest >= cursor:
            break
        cursor = oldest
    return rows
