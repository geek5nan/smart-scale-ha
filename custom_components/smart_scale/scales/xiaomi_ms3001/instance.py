"""Stable per-scale storage and HA action routing. Legacy entries keep their original names."""
from hashlib import sha256

def device_suffix(did):
    return "_" + sha256(str(did).encode()).hexdigest()[:16]


def suffix(entry):
    return device_suffix(entry.data["device_id"]) if (entry.unique_id or "").startswith("xiaomi:") else ""
