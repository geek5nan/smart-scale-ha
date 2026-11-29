"""Pick who stepped on a scale that does not identify its user."""
from dataclasses import dataclass

TOLERANCE_KG = 2.0
TOLERANCE_SHARE = 0.03
MARGIN_KG = 1.0
# People drift between weighings: after the first week the tolerance grows by
# half a kilo per week, up to four extra kilos.
DRIFT_FREE_DAYS = 7
DRIFT_KG_PER_WEEK = 0.5
DRIFT_MAX_KG = 4.0


@dataclass(frozen=True)
class Match:
    person: str | None
    reason: str  # matched / no_reference / too_far / ambiguous
    distance_kg: float | None = None


def tolerance(reference_kg: float, days: float | None) -> float:
    """How far today's weight may be from the reference; `days` since it, None for an entered weight."""
    drift = 0.0
    if days is not None and days > DRIFT_FREE_DAYS:
        drift = min(DRIFT_MAX_KG, DRIFT_KG_PER_WEEK * (days - DRIFT_FREE_DAYS) / 7)
    return max(TOLERANCE_KG, TOLERANCE_SHARE * reference_kg) + drift


def match(weight_kg: float, references: dict[str, tuple[float, float | None] | float]) -> Match:
    """references: member id -> (kg, days since) or a bare kg."""
    if not references:
        return Match(None, "no_reference")
    refs = {pid: ref if isinstance(ref, tuple) else (ref, None) for pid, ref in references.items()}
    ranked = sorted((abs(weight_kg - kg), pid, kg, days) for pid, (kg, days) in refs.items())
    distance, person, kg, days = ranked[0]
    if distance > tolerance(kg, days):
        return Match(None, "too_far", round(distance, 2))
    if len(ranked) > 1 and ranked[1][0] - distance < MARGIN_KG:
        return Match(None, "ambiguous", round(distance, 2))
    return Match(person, "matched", round(distance, 2))
