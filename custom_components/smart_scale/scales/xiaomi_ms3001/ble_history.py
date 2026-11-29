"""Keep BLE observations separate until the native report is uniquely identified."""
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .ble_protocol.report import decode_report
from .ble_protocol.wire import fields
from .model import PENDING


def positive_id(value):
    text = str(value)
    return text if text.isascii() and text.isdecimal() and int(text) > 0 else None


def member_index(archive):
    """Map full scale (Mi account, virtual ID) pairs to confirmed HA people."""
    index = defaultdict(set)
    for record in archive["records"].values():
        person = record["row"]["person"]
        cloud = record.get("detail", {}).get("NativeReport") or {}
        uid = positive_id(cloud.get("userId"))
        account = positive_id(cloud.get("accountId"))
        if uid and account and person != PENDING and person in archive["profiles"]:
            index[uid, "0" if account == uid else account].add(person)

    for uid, directory in archive.get("ble_directories", {}).items():
        for p in directory:
            for value in p["account_ids"]:
                account = positive_id(value)
                if account and p["id"] != PENDING:
                    index[uid, "0" if account == uid else account].add(p["id"])
    return index


def assign_reports(archive, owner_uid, directory):
    observations = archive.get("bluetooth", {})
    if not observations:
        return False
    changed = False
    uid = positive_id(owner_uid)
    if uid and any(uid in map(str, p["account_ids"]) for p in directory):
        # Keep confirmed identities available when cloud/BLE collection is disabled.
        directories = archive.setdefault("ble_directories", {})
        if directories.get(uid) != directory:
            directories[uid] = directory
            changed = True
        for p in directory:
            if archive["profiles"].get(p["id"]) != p["name"]:
                archive["profiles"][p["id"]] = p["name"]
                changed = True
    index = member_index(archive)
    for observation in observations.values():
        if observation["kind"] != "report":
            continue
        decoded = observation["decoded"]
        if "owner_uid" not in decoded or "virtual_id" not in decoded:
            # Older releases saved the original report but only decoded the second ID.
            decoded = decode_report(bytes.fromhex(observation["raw"]))
            observation["decoded"] = decoded
            changed = True
        person = PENDING
        if (decoded.get("body_fat_percent") or 0) > 0 or any(
            n > 0 for group in ("low_frequency", "high_frequency") for n in decoded[group].values()
        ):
            candidates = index.get((str(decoded["owner_uid"]), str(decoded["virtual_id"])), set())
            if len(candidates) == 1:
                person = next(iter(candidates))
        if observation.get("person") != person:
            observation["person"] = person
            changed = True
    return changed


def save_event(archive, event, zone):
    kind, packet, observed, received = event
    key = str(observed)
    records = archive.setdefault("bluetooth", {})
    existing = records.get(key, {})
    if kind == "lock":
        if existing:
            return False
        weight = fields(fields(fields(packet)[30])[13])[1] / 10
        decoded = {}
    else:
        if existing.get("raw") == packet.hex():
            return False
        decoded = decode_report(packet)
        weight = decoded["weight_kg"]
    timestamp = datetime.fromtimestamp(observed / 1000, ZoneInfo(zone)).isoformat()
    records[key] = dict(time=timestamp, weight=weight, raw=packet.hex(), kind=kind,
                        received=received, decoded=decoded)
    archive["profiles"].setdefault("unassigned", "Pending")
    return True


def history_rows(archive):
    native = dict(archive["records"])
    ble = archive["bluetooth"]
    indexed = {}
    for key, item in native.items():
        raw = item.get("detail", {}).get("MIoT", {}).get("raw")
        if raw:
            parts = raw.split("_")
            try:
                signature = tuple(map(float, [*parts[2:5], *parts[51:63]]))
            except ValueError:
                continue
            indexed.setdefault(signature, []).append(key)
    pairs = {}
    for key, observation in ble.items():
        d = observation["decoded"]
        impedance = [group.get(i, group.get(str(i), 0)) for group in
                     (d.get("low_frequency", {}), d.get("high_frequency", {})) for i in range(1, 7)]
        if all(v > 0 for v in impedance):
            sig = (observation["weight"], d["heart_rate_bpm"], d["body_fat_percent"], *impedance)
            pairs[key] = [k for k in indexed.get(sig, ())
                          if int(key)-45000 <= int(k) <= observation["received"]+5000]
    counts = Counter(k for keys in pairs.values() for k in keys)
    extra = []
    for key, observation in ble.items():
        matches = pairs.get(key, [])
        if observation.get("paired") in native:
            # The Mi Fitness record arrived first (cloud_sync.correlate): it stays the weighing.
            matches, counts[observation["paired"]] = [observation["paired"]], 1
        person = observation.get("person", PENDING)
        name = archive["profiles"].get(person, "Pending")
        if len(matches) == 1 and counts[matches[0]] == 1:
            k = matches[0]
            item = native[k]
            row = item["row"]
            if row["person"] == PENDING and person != PENDING:
                row = {**row, "person": person, "name": name}
            # The observation's own key may hold an older assignment, from when both were listed.
            aliases = [*item["detail"].get("Aliases", []), key]
            native[k] = {**item, "row": row, "detail": {**item["detail"], "Bluetooth": observation, "Aliases": aliases}}
            continue
        d = observation["decoded"]
        row = dict(time=observation["time"], weight=observation["weight"], person=person,
                   name=name, fat=d.get("body_fat_percent"), pulse=d.get("heart_rate_bpm"), can_check=False)
        detail = {"Date": row["time"], "ReportSource": "bluetooth",
                  "Report": {"weight": row["weight"], "body_fat_rate": row["fat"], "bpm": row["pulse"]},
                  "Bluetooth": observation}
        if observation.get("cloud_report"):
            # Mi Fitness's record of the same weighing, which arrived later.
            detail["NativeReport"] = observation["cloud_report"]
        extra.append((key, {"row": row, "detail": detail}))
    return [*native.items(), *extra]
