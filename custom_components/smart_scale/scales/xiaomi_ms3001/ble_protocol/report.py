"""Decode a complete MS3001 body report using only the standard library."""

from .wire import fields

# MS3001 app's WeightResult mapping, indexed by wire tag. The ten unlabeled
# regional fields stay in bia_raw until their scale and names are verified.
METRIC_NAMES = {
    1: "bodyFatRate",
    2: "muscleMass",
    3: "moistureRate",
    4: "boneMass",
    5: "proteinMass",
    6: "basalMetabolism",
    7: "bodyMoistureMass",
    8: "fatMass",
    9: "bodyAge",
    10: "visceralFat",
    11: "limbsSkeletalMuscleIndex",
    12: "bodyScore",
    13: "bmi",
    14: "somatotype",
    15: "standardWeight",
    16: "bodyShape",
    17: "whr",
    18: "recommendedCaloriesIntake",
    49: "upperLimbMuscleBalance",
    50: "lowerLimbMuscleBalance",
    51: "limbsMuscleBalance",
    52: "upperLimbFatBalance",
    53: "lowerLimbFatBalance",
    54: "limbsFatBalance",
    55: "weightControl",
    56: "fatControl",
    57: "muscleControl",
}
REGIONS = ("leftUpperLimb", "rightUpperLimb", "leftLowerLimb", "rightLowerLimb", "trunk")
for start, suffix in (
    (19, "MuscleMass"),
    (29, "MuscleMassLevel"),
    (34, "FatMass"),
    (44, "FatMassLevel"),
):
    METRIC_NAMES.update({start + i: region + suffix for i, region in enumerate(REGIONS)})


def metrics(bia):
    result = {}
    for tag, name in METRIC_NAMES.items():
        if tag in bia:
            value = bia[tag]
            if tag in (55, 56, 57):
                value = (value + 32768) % 65536 - 32768
            result[name] = value if tag in (6, 18) else value / 10
    return result


def decode_report(packet):
    outer = fields(packet)
    if (outer.get(1), outer.get(2)) != (32, 12):
        raise ValueError("Expected a scale body report")
    body = fields(fields(outer[30])[12])
    weight = body[4] / 10
    if weight <= 0:
        raise ValueError("Invalid BLE measurement")
    bia = fields(body.get(8, b""))
    low = fields(body.get(6, b""))
    high = fields(body.get(7, b""))
    heart = body.get(9)
    fat = bia[1] / 10 if 1 in bia else None
    virtual_id = fields(body.get(2, b"")).get(1)
    detail = dict(
        weight_kg=weight,
        heart_rate_bpm=heart,
        body_fat_percent=fat,
        metrics=metrics(bia),
        bia_raw=bia,
        low_frequency=low,
        high_frequency=high,
        account_id=virtual_id,  # Historical name retained for existing consumers.
        owner_uid=fields(body.get(1, b"")).get(1),
        virtual_id=virtual_id,
        report_type=body.get(3),
    )
    return detail
