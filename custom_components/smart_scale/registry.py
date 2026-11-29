"""Every brand the integration knows, in the order "Add entry" lists them.

To support a new scale, write scales/<maker>_<model>/ with a BRAND and list it here.
"""
from .brand import Brand
from .const import model
from . import household
from .scales import afu_fg2508wb, xiaomi_ms3001

BRANDS: dict[str, Brand] = {b.model: b for b in (xiaomi_ms3001.BRAND, afu_fg2508wb.BRAND, household.BRAND)}


def brand_of(entry) -> Brand:
    return BRANDS[model(entry)]
