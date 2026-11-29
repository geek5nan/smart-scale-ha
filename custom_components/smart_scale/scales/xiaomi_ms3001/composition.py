"""MS3001 composition for a given person, from the twelve impedances of a weighing.

Used when the person is decided outside the scale: a weighing assigned in Home
Assistant, or uploaded to Mi Fitness by a claim. The figures come from the V432
model in v432/; without that package only weight and BMI are given.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

try:
    from .v432 import calculate as v432
except ImportError:  # the package was removed; see v432/__init__.py
    v432 = None

PAIRS = ("12", "13", "14", "23", "24", "34")  # electrode pairs, in the order the scale reports them
IMPEDANCE = tuple(band + pair for band in ("lfz", "hfz") for pair in PAIRS)
# V432 outputs in the order of the Mi Fitness report slots 4-50 (see claims.upload_record).
SDK_FIELDS = """bfp bmi slm bmc bwm bwp pm bfm limbmi lam ram llm rlm tm lafm rafm llfm rlfm tfm
bmr vfr ma sbc sbw whr cin lam_s ram_s llm_s rlm_s tm_s lafm_s rafm_s llfm_s rlfm_s tfm_s bt bs
eoma eoml eomb eofa eofl eofb wc mc fc""".split()
# The first 26 outputs under the report's own parameter names (the order of the MIoT report).
PARAMETERS = dict(zip(SDK_FIELDS, """body_fat_rate bmi muscle_mass bone_mass body_moisture_mass moisture_rate
protein_mass fat_mass limbs_skeletal_muscle_index left_upper_limb_muscle_mass right_upper_limb_muscle_mass
left_lower_limb_muscle_mass right_lower_limb_muscle_mass trunk_muscle_mass left_upper_limb_fat_mass
right_upper_limb_fat_mass left_lower_limb_fat_mass right_lower_limb_fat_mass trunk_fat_mass basal_metabolism
visceral_fat body_age body_score standard_weight whr recommended_calories_intake""".split()))
PARAMETERS.update(wc="weight_control", mc="muscle_control", fc="fat_control")
# Level and balance codes (`*_s`, `eo*`, `bt`, `bs`) are left out: their coding has not been
# checked against the scale's own report.


def impedances(detail: dict) -> list[int] | None:
    """The twelve raw impedances (low frequency first), from whichever report carries them."""
    bluetooth = (detail.get("Bluetooth") or {}).get("decoded") or {}
    groups = (bluetooth.get("low_frequency") or {}, bluetooth.get("high_frequency") or {})
    values = [group.get(i, group.get(str(i))) for group in groups for i in range(1, 7)]
    for name in ("Report", "NativeReport", "PendingClaim"):  # MIoT, Mi Fitness and its pending queue
        if all(values):
            break
        report = detail.get(name) or {}
        values = [report.get(k) for k in IMPEDANCE]
    if not all(values):
        raw = ((detail.get("MIoT") or {}).get("raw") or "").split("_")
        values = [_number(v) for v in raw[51:63]] if len(raw) == 66 else []
    if len(values) != 12 or not all(isinstance(v, (int, float)) and v > 0 and v == int(v) for v in values):
        return None
    return [int(v) for v in values]


def _number(text):
    try:
        return float(text)
    except ValueError:
        return None


def for_person(male: bool, age: int, height_cm: float, weight_kg: float, values: list[int] | None):
    """(household metrics, report parameters) for this person, or BMI alone when V432 cannot be used."""
    metrics = {"weight": weight_kg, "bmi": round(weight_kg / (height_cm / 100) ** 2, 1)} if height_cm else {"weight": weight_kg}
    if v432 is None or values is None:
        return metrics, {}
    try:
        out = v432(sex=1 if male else 0, age=int(age), height_cm=float(height_cm), weight_kg=float(weight_kg), impedances=values)
    except ValueError:
        return metrics, {}
    parameters = {name: out["out_" + key] for key, name in PARAMETERS.items()}
    metrics.update(bmi=out["out_bmi"], body_fat=out["out_bfp"], fat_mass=out["out_bfm"],
                   lean_mass=round(weight_kg - out["out_bfm"], 1), body_water=out["out_bwp"],
                   basal_metabolism=out["out_bmr"], muscle_mass=out["out_slm"], bone_mass=out["out_bmc"],
                   visceral_fat=out["out_vfr"], method="v432")
    return metrics, parameters


async def calculate(hass, profile, source):
    """All 57 outputs for a Mi Fitness member profile and a claim's source record, for the upload."""
    try:
        zone = ZoneInfo(hass.config.time_zone)
        birthday = datetime.fromtimestamp(int(profile["birth"]) / 1000, zone).date()
        today = datetime.now(zone).date()
        age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
        sex = {1: 1, 2: 0}[int(profile["sex"])]
        values = [source[k] for k in IMPEDANCE]
        if not all(v == int(v) and 0 < v <= 2147483647 for v in values):
            raise ValueError("Invalid impedance")
        values = [int(v) for v in values]
        height, weight = float(profile["height"]), round(float(source["weight"]) * 10) / 10
    except (KeyError, OSError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("The member profile or impedance is incomplete; the unclaimed item was kept") from exc
    if v432 is None:
        raise ValueError("The V432 module is not installed; claim records with impedance in the Mi Fitness app")
    try:
        result = await hass.async_add_executor_job(
            lambda: v432(sex=sex, age=age, height_cm=height, weight_kg=weight, impedances=values))
    except ValueError as exc:
        raise ValueError("The member age, height or weight is outside the range of the Mi Fitness model") from exc
    if len(result) != 57 or result["out_bfp"] <= 0:
        raise ValueError("The local calculation did not return full body composition")
    return result
