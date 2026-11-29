"""Body composition from a person's profile and foot-to-foot impedance.

Fat-free mass follows Segal et al. (1988), Am J Clin Nutr 47:7-14, which gives
separate equations for leaner and fatter men and women. Choosing between them by
the lean equation's own result jumps about ten points at the boundary, so the
two are blended linearly across a band around the published cut-off, using the
fatter equation's estimate as the selector.

Water uses the usual 73.2 % hydration of fat-free mass, and basal metabolism the
Katch-McArdle form 370 + 21.6 x FFM, which is also what the MS3001 V432 library
reports. These are estimates from a single foot-to-foot path, not segmental data.
"""
from dataclasses import dataclass

METHOD = "segal1988_foot_to_foot"
ADULT_AGE = 18
# (blend start, blend end) in body-fat percent from the fatter equation
BANDS = {True: (17.0, 23.0), False: (27.0, 33.0)}
HYDRATION = 0.732


@dataclass(frozen=True)
class Profile:
    male: bool
    age: int
    height_cm: float


def _clamp(value, low, high):
    return max(low, min(high, value))


def segal_ffm(profile: Profile, weight_kg: float, resistance: float) -> float:
    h2, w, r, age = profile.height_cm ** 2, weight_kg, resistance, profile.age
    if profile.male:
        lean = 9.33285 + 0.0006636 * h2 - 0.02117 * r + 0.62854 * w - 0.1238 * age
        fat = 14.52435 + 0.0008858 * h2 - 0.02999 * r + 0.42688 * w - 0.07002 * age
    else:
        lean = 10.43485 + 0.00064602 * h2 - 0.01397 * r + 0.42087 * w
        fat = 9.37938 + 0.00091186 * h2 - 0.01466 * r + 0.29990 * w - 0.07012 * age
    start, end = BANDS[profile.male]
    share = _clamp((100 * (w - fat) / w - start) / (end - start), 0.0, 1.0)
    return lean * (1 - share) + fat * share


def estimate(profile: Profile, weight_kg: float, resistance: float | None) -> dict:
    """BMI always; the rest only for adults with a usable impedance."""
    result = {"bmi": round(weight_kg / (profile.height_cm / 100) ** 2, 1)}
    if resistance is None or profile.age < ADULT_AGE:
        return result
    ffm = _clamp(segal_ffm(profile, weight_kg, resistance), weight_kg * 0.4, weight_kg * 0.97)
    fat_percent = 100 * (weight_kg - ffm) / weight_kg
    return result | {
        "body_fat": round(fat_percent, 1),
        "fat_mass": round(weight_kg - ffm, 1),
        "lean_mass": round(ffm, 1),
        "body_water": round(100 * HYDRATION * ffm / weight_kg, 1),
        "basal_metabolism": round(370 + 21.6 * ffm),
        "method": METHOD,
    }


def impedance_quality(low: float, high: float, recent_lows: list[float]) -> str:
    """'ok' or 'suspicious'. Good contact gave a high/low ratio of 0.90-0.91."""
    if not low or not high or not 0.83 <= high / low <= 0.97:
        return "suspicious"
    # Two earlier readings already give a usable reference: standing across the
    # electrodes dropped both frequencies by a third while keeping a normal ratio.
    if len(recent_lows) >= 2:
        ordered = sorted(recent_lows)
        median = ordered[len(ordered) // 2]
        if abs(low - median) > 0.2 * median:
            return "suspicious"
    return "ok"
