"""One archive for the single MS3001 device; dates in the export retain milliseconds."""
from datetime import datetime
from zoneinfo import ZoneInfo



PENDING = "unassigned"


def stamp(time):
    return round(datetime.fromisoformat(time).timestamp() * 1000)


def assign(data, result, zone="Asia/Singapore"):
    person, name = result.get("person_id"), result.get("member")
    if result.get("status") != "confirmed" or not person or not name:
        return False
    record = data["records"].get(str(result.get("measured_ms")))
    if not record:
        if not (result.get("device_verified") and result.get("member_verified") and result.get("weight")):
            return False
        measured = result["measured_ms"]
        time = datetime.fromtimestamp(measured / 1000, ZoneInfo(zone)).isoformat()
        record = {"row":{"time":time, "weight":result["weight"], "person":PENDING, "name":"Pending"},
                  "detail":{"Date":time, "Report":{"weight":result["weight"]}, "ReportSource":"cloud"}}
        data["records"][str(measured)] = record
    row = record["row"]
    changed = (row["person"], row["name"]) != (person, name)
    if result.get("device_verified") and result.get("member_verified") and result.get("composition"):
        detail = record.setdefault("detail", {"Date": row["time"]})
        metrics = detail.setdefault("Report", {"weight": row["weight"]})
        fields = {"bodyFatRate":"body_fat_rate", "bmi":"bmi", "muscleMass":"muscle_mass", "fatMass":"fat_mass"}
        for field, value in result["composition"].items():
            if field in fields and metrics.get(fields[field]) != value:
                metrics[fields[field]] = value
                changed = True
        fat = metrics.get("body_fat_rate")
        if fat is not None and row.get("fat") != fat:
            row["fat"] = fat
            changed = True
        source = "miot+cloud" if detail.get("MIoT") else "cloud"
        if detail.get("ReportSource") != source:
            detail["ReportSource"] = source
            changed = True
    if not changed:
        return False
    row.update(person=person, name=name)
    data["profiles"][person] = name
    return True


def merge_receipt(archive, stamp_key, receipt, directory, zone="Asia/Singapore", *, device_id):
    """Merge a verified claim by account, device and measurement key. Safe to replay."""
    if receipt.get("stage") != "done":
        return False
    report = receipt.get("final_report")
    if not report or (str(report.get("deviceId")) != device_id or str(report.get("createTime")) != stamp_key
            or str(report.get("accountId")) != str(receipt.get("account"))
            or report.get("weight") != receipt.get("weight") or not report.get("sn")):
        return False
    people = [p for p in directory if str(receipt["account"]) in list(map(str, p["account_ids"]))]
    if len(people) != 1:
        return False
    person = people[0]
    if receipt.get("person_id", person["id"]) != person["id"]:
        return False
    record = archive["records"].get(stamp_key)
    if record:
        row = record["row"]
        raw = record.get("detail", {}).get("MIoT", {}).get("raw")
        if (row["weight"] != report["weight"] or row["person"] not in (PENDING, person["id"])
                or (raw and (len(raw.split("_")) != 66 or raw.split("_")[-2:] != [str(report["sn"]),stamp_key]))):
            return False
    composition = {k:report[k] for k in ("bodyFatRate","muscleMass","bmi","fatMass")
                   if report.get("bodyFatRate",0) > 0 and k in report}
    changed = assign(archive, {"status":"confirmed", "person_id":person["id"], "member":person["name"],
                     "measured_ms":int(stamp_key), "device_verified":True, "member_verified":True,
                     "weight":report["weight"], "composition":composition}, zone)
    detail = archive["records"][stamp_key].setdefault("detail", {})
    for key, value in (("NativeReport",report),("SDKReport",receipt.get("sdk_report"))):
        if value and detail.get(key) != value:
            detail[key] = dict(value)
            changed = True
    return changed


def update_profiles(data, directory):
    names = {p["id"]: p["name"] for p in directory}
    changed = any(data["profiles"].get(key) != name for key, name in names.items())
    data["profiles"].update(names)
    for record in data["records"].values():
        row = record["row"]
        name = names.get(row["person"])
        if name is not None and row.get("name") != name:
            row["name"] = name
            changed = True
    return changed


def views(data):
    months, years, latest, counts = {}, {}, {}, {}
    items = data["records"].items()
    if data.get("bluetooth"):
        from .ble_history import history_rows
        items = history_rows(data)
    records = sorted(items, key=lambda item:int(item[0]), reverse=True)
    for _, record in records:
        row = record["row"]
        year, month = row["time"][:7].split("-")
        key = "history_" + year + "_" + month
        bucket = months.setdefault(key, [])
        bucket.append(row)
        info = years.setdefault(year, {"months": [], "counts": {"all": 0}})
        if len(bucket) == 1:
            info["months"].append(month)
        person = row["person"]
        info["counts"]["all"] += 1
        info["counts"][person] = info["counts"].get(person, 0) + 1
        counts[person] = counts.get(person, 0) + 1
        latest.setdefault(person, record)
    total = len(records)
    newest = records[0] if records else None
    index = {"years": years, "count": total}
    if newest:
        index.update(latest_ms=int(newest[0]), latest_person=newest[1]["row"]["name"])
    result = {"history_index": (total, index)}
    for key, rows in months.items():
        result[key] = (len(rows), {"rows": rows, "count": len(rows)})
    for person, name in data["profiles"].items():
        record = latest.get(person, {})
        row = record.get("row", {})
        detail = dict(record.get("detail", {}))
        detail.setdefault("Report", {k:row[v] for k,v in (("weight","weight"),("body_fat_rate","fat"),("bpm","pulse"))
                                     if row.get(v) is not None})
        detail.update(Date=row.get("time"), Person={"id": person, "name": name}, record_count=counts.get(person, 0))
        result[person + "_full_report"] = (row.get("time"), detail)
    return result
