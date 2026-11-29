"""Member writes are explicit; the read-only reconcile action never enters this module."""
import asyncio
import math

from .composition import IMPEDANCE, SDK_FIELDS
from ...vendors.xiaomi.fitness import MutationRejected, pending_rows


def selected_member(people, person_id):
    choices = [p for p in people if p["id"] == person_id]
    if len(choices) != 1:
        raise ValueError("The chosen member is not recognised")
    person = choices[0]
    ids = person.get("account_ids", [])
    if len(ids) != 1 or not str(ids[0]).isdecimal():
        raise ValueError("The member has no unique Xiaomi member ID")
    account = str(ids[0])
    if sum(account in [str(v) for v in p.get("account_ids", [])] for p in people) != 1:
        raise ValueError("The Xiaomi member ID maps to several Home Assistant members")
    return person, account


async def readback(fetch, uid, account, stamp, weight, serial, device_id):
    reports = await fetch("pull", {"did": device_id, "uid": int(uid), "createTime": stamp + 1, "pageSize": 50})
    device = [r for r in reports if r["createTime"] == stamp and str(r.get("deviceId")) == device_id]
    if len(reports) >= 50 and min(r["createTime"] for r in reports) >= stamp:
        raise ValueError("The device report page does not fully cover the measurement time")
    if device and (len(device) != 1 or str(device[0].get("accountId")) != account
                   or device[0].get("weight") != weight or str(device[0].get("sn")) != serial):
        raise ValueError("The existing device report differs in member, weight or device; claim stopped")
    matched = {}
    seen = set()
    page = 1
    while True:
        rows = await fetch("list", {"accountId": account, "page": page, "pageSize": 50})
        old_count = len(seen)
        for row in rows:
            key = str(row["id"])
            seen.add(key)
            if row["createTime"] == stamp:
                matched[key] = row
        if len(rows) < 50 or min(r["createTime"] for r in rows) < stamp:
            break
        if old_count == len(seen) or page >= 1000:
            raise ValueError("The member history paging did not finish")
        page += 1
    if bool(device) != bool(matched):
        raise ValueError("The device report and member history do not agree yet; try again later")
    if not device:
        return None
    return same_record(device[0], matched, weight)


def same_record(report, member_rows, weight):
    """The device report, once the member's history positively holds the same record.

    Member history rows carry no device or serial, but they share the record ID with device
    reports. Only that ID ties a member row to this scale: another scale's row for the same
    account, time and weight has a different ID and proves nothing.
    """
    record_id = report.get("id")
    if record_id in (None, ""):
        raise ValueError("The device report has no record ID to match against the member history; the unclaimed item was kept")
    row = member_rows.get(str(record_id))
    if row is None:
        raise ValueError("The member history has no record with this report's ID; the unclaimed item was kept")
    others = [r for key, r in member_rows.items() if key != str(record_id)]
    if others:
        raise ValueError("The member history has other records at the same time; the unclaimed item was kept")
    if row["weight"] != weight or any(row.get(k) is not None and report.get(k) is not None and row[k] != report[k]
                                      for k in (*IMPEDANCE, "heartRate")):
        raise ValueError("The member record differs from the device report; the unclaimed item was kept")
    return report


def upload_record(uid, account, source, serial, calculated=None, *, device_id):
    # Android takes the weight-only branch when any of the twelve impedances is zero.
    keys = IMPEDANCE
    if any(type(source.get(k)) not in (int, float) or not math.isfinite(source[k]) for k in keys):
        raise ValueError("The unclaimed record has no valid impedance fields, so its report type is unknown; it was kept")
    if all(source[k] != 0 for k in keys) and calculated is None:
        raise ValueError("This record has all 12 impedance readings and needs body composition computed for the member; claim it in the app, then check the member in Home Assistant")
    slots = ["0"] * 65
    for i in [*range(4, 24), 27, 28, 48, 49, 50]:
        slots[i] = "0.0"
    slots[:3] = ["1", str(uid), str(float(source["weight"]))]
    if calculated is not None:
        slots[3] = str(int(source["heartRate"]))
        slots[4:51] = [str(calculated["out_"+k]) for k in SDK_FIELDS]
        slots[23] = str(float(slots[23]))
        slots[51:63] = [str(int(source[k])) for k in keys]
    slots[63:] = [account, serial]
    return [{"did": device_id, "model": "yunmai.scales.ms3001", "createTime": source["createTime"],
             "data": "_".join(slots)}]


def backup_payload(uid, account, source, serial, report, device_id):
    # Prefer the cloud's original upload if its identity and layout can be checked.
    raw = report.get("data")
    if isinstance(raw, str) and raw:
        parts = raw.split("_")
        if (len(parts) != 65 or parts[0] != "1" or parts[1] != str(uid)
                or parts[-2:] != [account, serial] or float(parts[2]) != source["weight"]):
            raise ValueError("The existing report format cannot be verified; the unclaimed item was kept")
        return [{"did": device_id, "model": "yunmai.scales.ms3001", "createTime": source["createTime"], "data": raw}]
    metadata = {"id","userId","accountId","deviceId","model","sn","createTime","updateTime",
                "dataVersion","fromSource","data","weight"}
    if any(v not in (None, 0, "") for k,v in report.items() if k not in metadata):
        raise ValueError("The existing report has values that cannot be restored as they were; the unclaimed item was kept")
    return upload_record(uid, account, source, serial, device_id=device_id)


def check_metrics(report, info):
    for key, expected in info.get("expected", {}).items():
        value = report.get(key)
        if type(value) not in (int, float) or not math.isclose(value, expected, abs_tol=0.0001):
            raise ValueError(f"{key} read back from the cloud differs from the local calculation; stopped")


async def upload(fetch, uid, person, account, source, serial, prior, persist, calculate=None, *, device_id):
    """Upload, as the member's record, a weighing Mi Fitness never received (Home Assistant read it over
    Bluetooth, so the scale did not upload it). Idempotent: a journal entry is written before the upload,
    and nothing is sent again until the earlier one has been read back."""
    stamp, weight = source["createTime"], source["weight"]
    if not serial or serial == "0" or not math.isfinite(weight) or weight <= 0:
        raise ValueError("No verifiable device serial or weight")
    if prior and (prior.get("kind") != "upload" or prior["account"] != account or prior["weight"] != weight):
        raise ValueError("This weighing already has another upload or claim; check it first")
    info = dict(prior or {"kind": "upload", "account": account, "weight": weight})

    async def save(stage):
        info["stage"] = stage
        await persist(dict(info))

    report = await readback(fetch, uid, account, stamp, weight, serial, device_id)
    if report is None:
        if info.get("stage") not in (None, "rejected"):
            raise ValueError("An earlier upload has not been read back yet; not writing again until the next sync checks it")
        calculated = None
        if calculate and all(source.get(k) for k in IMPEDANCE):
            calculated = await calculate(source)
            info["expected"] = {k: source[k] for k in IMPEDANCE}
            info["expected"].update(bodyFatRate=calculated["out_bfp"], bmi=calculated["out_bmi"],
                                    muscleMass=calculated["out_slm"], fatMass=calculated["out_bfm"])
        info["payload"] = upload_record(uid, account, source, serial, calculated, device_id=device_id)
        await save("submitted")
        try:
            await fetch("add", info["payload"])
        except MutationRejected:
            await save("rejected")
            raise
        report = await readback(fetch, uid, account, stamp, weight, serial, device_id)
        if report is None:
            raise ValueError("Uploaded, but the member record has not been read back yet; the next sync checks it")
    check_metrics(report, info)
    info["final_report"] = report
    info["person_id"] = person["id"]
    await save("done")
    return report


async def claim(fetch, uid, person, account, stamp, claim_id, weight, serial, prior, persist, wait=asyncio.sleep, calculate=None, *, device_id):
    if not serial or serial == "0" or not math.isfinite(weight) or weight <= 0:
        raise ValueError("No verifiable device serial or weight")
    if prior and (prior["account"] != account or prior["claim_id"] != claim_id or prior["weight"] != weight):
        raise ValueError("This measurement already has another claim request; check that one first")

    async def source_row():
        same = [r for r in await pending_rows(fetch, device_id) if r["createTime"] == stamp]
        if not same:
            return None
        if len(same) != 1 or str(same[0]["id"]) != claim_id or same[0]["weight"] != weight:
            raise ValueError("The unclaimed item changed or its time is not unique; refresh the list")
        return same[0]

    async def verify():
        return await readback(fetch, uid, account, stamp, weight, serial, device_id)

    source = await source_row()
    if not source and not prior:
        raise ValueError("The item is no longer in the Xiaomi unclaimed list; refresh the list")
    report = await verify()
    info = dict(prior or {"account": account, "claim_id": claim_id, "weight": weight, "source": source})
    stage = info.get("stage")
    wrote = False

    async def save(stage_name):
        info["stage"] = stage_name
        await persist(dict(info))

    async def submit(stage_name, rejected):
        await save(stage_name)
        try:
            await fetch("add", info["payload"])
        except MutationRejected:
            await save(rejected)
            raise

    if source:
        if stage in ("done", "restoring", "restore_rejected"):
            raise ValueError("The unclaimed item reappeared; stopped, check the Xiaomi records")
        if report is None:
            if stage not in (None, "rejected"):
                raise ValueError("An earlier request has not been read back yet; try again later. Not writing again")
            calculated = None
            if calculate and all(source.get(k) for k in IMPEDANCE):
                calculated = await calculate(source)
                info["sdk_report"] = dict(calculated)
                info["expected"] = {k: source[k] for k in (*IMPEDANCE, "heartRate")}
                info["expected"].update(bodyFatRate=calculated["out_bfp"], bmi=calculated["out_bmi"],
                                        muscleMass=calculated["out_slm"], fatMass=calculated["out_bfm"])
            info["payload"] = upload_record(uid, account, source, serial, calculated, device_id=device_id)
            await submit("submitted", "rejected")
            wrote = True
            report = await verify()
            if report is None:
                raise ValueError("Submitted, but the member record has not been read back yet; the unclaimed item was kept, check later")
        if "payload" not in info:
            info["payload"] = backup_payload(uid, account, source, serial, report, device_id)
        check_metrics(report, info)
        info["verified_report"] = report
        if stage == "deleting":
            raise ValueError("The result of an earlier clean-up request is not known yet; check later")
        if await source_row():
            await save("deleting")
            try:
                await fetch("deleteByDidAndCreateTime", [{"did": device_id, "createTime": stamp}])
            except MutationRejected:
                await save("delete_rejected")
                raise
        if await source_row():
            raise ValueError("The member record is confirmed but the unclaimed item is still there; check later")
        report = await verify()

    if report is None:
        if info.get("stage") not in ("deleting", "verified", "restore_rejected"):
            raise ValueError("The member record has not been read back yet; not submitting again, check later")
        if "payload" not in info:
            raise ValueError("No verified backup of the original report, so it cannot be restored automatically")
        await wait(2)
        if await source_row():
            raise ValueError("The Xiaomi unclaimed item is still there; restore stopped")
        report = await verify()
        if report is None:
            info["restore_attempted"] = True
            await submit("restoring", "restore_rejected")
            report = await verify()
            if report is None:
                raise ValueError("Restore submitted, but the member record has not been read back yet; checking again only reads")
    if info.get("verified_report"):
        previous = info["verified_report"]
        if any(report.get(k) != v for k, v in previous.items() if k not in ("id","updateTime","fromSource")):
            raise ValueError("The restored report differs from the one before clean-up; check the original backup")
    if await source_row():
        raise ValueError("The Xiaomi unclaimed item is still there; refresh and check")
    check_metrics(report, info)
    info["final_report"] = report
    info["person_id"] = person["id"]
    await save("done")
    return {"measured_ms":stamp,"person_id":person["id"],"member":person["name"],"status":"confirmed",
            "added":wrote,"restored":bool(info.get("restore_attempted")), "queue_removed":True,
            "composition":{k:report[k] for k in ("bodyFatRate","bmi","muscleMass","fatMass") if k in info.get("expected",{})},
            "weight":weight,"device_verified":True,"member_verified":True}
