import re


def parse_credentials(item, device):
    if not isinstance(item, dict):
        raise ValueError("Invalid Bluetooth binding")
    address = str(item.get("mac", "")).replace(":", "").replace("-", "")
    if (
        item.get("device") != device
        or item.get("owner") is not True
        or not re.fullmatch(r"[0-9]+", str(item.get("uid", "")))
        or not re.fullmatch(r"[0-9A-Fa-f]{32}", str(item.get("key", "")))
        or not re.fullmatch(r"[0-9A-Fa-f]{12}", address)
    ):
        raise ValueError("The Bluetooth binding does not match the device or has invalid fields")
    return str(item["uid"]), bytes.fromhex(item["key"]), True, item["mac"]


