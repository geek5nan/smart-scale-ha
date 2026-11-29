"""MS3001 body composition (the scale's V432 model), reimplemented in standard-library Python.

From a member's sex, age, height, the weight and the twelve raw impedances the
scale reports, it returns the 57 `out_*` figures the Mi Fitness app derives.
It lets Home Assistant give a weighing the scale did not attribute the same
figures the scale would, and lets a Mi Fitness claim upload a full report.

This is an independent implementation written for interoperability with a scale
the user owns. It contains no code from Xiaomi, Yunmai or Chipsea and is not
affiliated with them. The coefficients in calibration.py were fitted and
checked against the outputs of the V432 version the scale uses: 3367 of 4000
random inputs matched exactly and the other 633 were rejected by both. Inputs
outside 18-99 years, 90-220 cm, 20-150 kg or BMI 10-90 raise ValueError.

The integration works without this package: delete the directory and weighings
it would have computed show weight and BMI only.
"""

from bisect import bisect_right
from math import ceil, isfinite, trunc
from struct import pack, unpack

from .calibration import MODELS, SHAPE
from .regional import clip, regional


def f32(value):
    return unpack("<f", pack("<f", value))[0]


def shortest_float(value):
    """Return the shortest decimal number with the same binary32 representation."""
    number = f32(value)
    for digits in range(1, 10):
        candidate = float(format(number, f".{digits}g"))
        if f32(candidate) == number:
            return candidate
    raise ArithmeticError("binary32 formatting failed")


def tenth(value):
    # The SDK narrows x*100 to binary32 before rounding to the nearest tenth.
    hundredths = trunc(f32(value * 100))
    rounded = (abs(hundredths) + 5) // 10
    return (-rounded if hundredths < 0 else rounded) / 10


def rounded_bmr(value):
    # V432 uses a signed 16-bit intermediate for tenths of kcal/day.
    # Preserve its overflow behavior so consumers can detect anomalous SDK values.
    def signed_short(integer):
        return (integer + 32768) % 65536 - 32768

    tenths = trunc(value * 10)
    quotient = trunc(signed_short(tenths) / 10)
    if tenths - 10 * quotient > 4:
        tenths += 10
    return trunc(signed_short(tenths) / 10)


def sdk_sqrt(value):
    root = value / 2
    for _ in range(101):
        difference = root * root - value
        if abs(difference) <= 1e-10:
            break
        root -= difference / (2 * root)
    return root


def segments(paths, weight_tenths):
    # v112 normalizes six measured electrode paths into five segment impedances.
    a, b, c, d, e, f = [
        trunc(((code & 65535) - 1000 - 4 * weight_tenths) / 2) & 65535 for code in paths
    ]
    return [
        (trunc(v) & 65535) / 10
        for v in (
            (a + e - c) / 2,
            (a + c - e) / 2,
            (b + c + d + e - 2 * a - 2 * f) / 4,
            (f + e - d) / 2,
            (f + d - e) / 2,
        )
    ]


def dot(values, coefficients):
    # Keep the V432 order of floating-point additions at rounding boundaries.
    result = 0.0
    for value, coefficient in zip(values, coefficients):
        result += value * coefficient
    return result


def calculate(sex, age, height_cm, weight_kg, impedances):
    """Calculate the adult research report from a complete 12-path measurement."""
    if type(sex) is not int or sex not in (0, 1) or type(age) is not int or not 18 <= age <= 99:
        raise ValueError("Unsupported adult profile")
    if not all(
        type(x) in (int, float) and -1000 < x < 1000 and isfinite(x) for x in (height_cm, weight_kg)
    ):
        raise ValueError("Invalid height or weight")
    height = round(height_cm * 10) / 10
    weight_tenths = round(weight_kg * 10)
    weight = weight_tenths / 10
    if not 90 <= height <= 220 or not 20 <= weight <= 150:
        raise ValueError("Outside supported measurements")
    bmi = weight / (height * height) * 10000
    if not 10 <= bmi <= 90:
        raise ValueError("Outside V432 BMI range")
    if (
        not isinstance(impedances, (list, tuple))
        or len(impedances) != 12
        or any(type(x) is not int or not 0 < x <= 2147483647 for x in impedances)
    ):
        raise ValueError("Expected twelve positive integer impedances")
    paths = segments(impedances[:6], weight_tenths) + segments(impedances[6:], weight_tenths)

    root_height, root_weight = sdk_sqrt(height), sdk_sqrt(weight)
    root_paths = [sdk_sqrt(x) for x in paths]

    def model(name):
        factors = MODELS[name]
        linear = height * factors[0] + weight * factors[1] + dot(paths, factors[2:12])
        profile_roots = root_height * factors[12] + root_weight * factors[13]
        return linear + profile_roots + dot(root_paths, factors[14:24]) + factors[24]

    fat_percent = clip(model("fat_percent") - 2, 3, 55)
    fat_kg = weight * fat_percent / 100
    bone_kg = tenth(clip(model("bone_mass"), 0.3, 5))
    muscle_kg = tenth(clip(weight - fat_kg - bone_kg, 4, 145.2))
    water_percent = tenth(clip(model("water_percent") + 2, 35, 75))
    water_kg = tenth(weight * water_percent / 100)
    visceral = clip(model("visceral"), 1, 59)
    bmr = clip((weight - fat_kg) * 21.6 + 370, 400, 3500)
    std_weight = clip((21.564 if sex else 20.917) * height * height / 10000, 16, 105)
    result = {
        "out_bmi": tenth(bmi),
        "out_bfp": tenth(fat_percent),
        "out_bfm": tenth(fat_kg),
        "out_bmc": bone_kg,
        "out_slm": muscle_kg,
        "out_bwp": water_percent,
        "out_bwm": water_kg,
        "out_pm": clip(muscle_kg - water_kg, 1.0, 48.0),
        "out_vfr": int(visceral + 0.5),
        "out_bmr": rounded_bmr(bmr),
        "out_sbw": f32(std_weight),
        "out_wc": tenth(std_weight - weight),
    }
    result.update(regional(model, tenth, sex, muscle_kg, std_weight))
    result.update(regional(model, tenth, sex, tenth(fat_kg), std_weight, fat=True))
    waist = clip(model("waist"), 60, 140)
    hip = clip(model("hip"), 70, 130)
    result["out_whr"] = tenth(clip(waist / hip, 0.6, 1.5))
    limb_mass = sum(result["out_" + k] for k in ("lam", "ram", "llm", "rlm"))
    result["out_limbmi"] = tenth(clip(limb_mass / int(height) ** 2 * 10000, 3, 90))
    for prefix, names in (
        ("eom", ("lam", "ram", "llm", "rlm", "tm")),
        ("eof", ("lafm", "rafm", "llfm", "rlfm", "tfm")),
    ):
        levels = [result["out_" + k + "_s"] for k in names]
        result["out_" + prefix + "a"] = abs(levels[0] - levels[1])
        result["out_" + prefix + "l"] = abs(levels[2] - levels[3])
        result["out_" + prefix + "b"] = max(levels) - min(levels)
    result["out_wc"] = clip(result["out_wc"], -100.0, 100.0)
    result["out_fc"] = clip(tenth(std_weight * (0.25 - 0.08 * sex) - tenth(fat_kg)), -65.0, 45.0)
    result["out_mc"] = clip(tenth(result["out_wc"] - result["out_fc"]), -77.0, 77.0)
    standard_fat = 15 if sex else 23
    standard_bmr = std_weight * 21.6 * (100 - standard_fat) / 100 + 370
    actual_muscle = clip(weight - fat_kg - bone_kg, 4, 145.2)
    score_delta = (
        -1.48615435 * (weight - std_weight)
        + 0.129089458 * (bmr - standard_bmr)
        + 0.591458258 * (fat_percent - standard_fat)
        - 0.000405611446 * (actual_muscle / weight * 100 - (100 - standard_fat) * 0.944)
    )
    result["out_ma"] = clip(age - clip(ceil(score_delta / 2.5), -10, 2) - 4, 18, 100)
    result["out_sbc"] = clip(int(score_delta + 84), 65, 100)
    result["out_cin"] = clip(int(result["out_bmr"] * 1.45 + 0.5), 400, 7000)
    bf = result["out_bfp"]
    bmi = result["out_bmi"]
    low, high = (10, 20) if sex else (18, 28)
    mid = (low + high) / 2
    # Rows are BMI bands, columns are sex-specific body-fat bands.
    body_types = ((-5, -4, -4, -3), (-2, -1, 0, -3), (1, 1, 0, 2), (3, 3, 2, 4))
    result["out_bt"] = body_types[bisect_right((18.5, 21.25, 24), bmi)][
        bisect_right((low, mid, high), bf)
    ]
    dims = (height, weight, bmi, sex)
    features = (*dims, *(sdk_sqrt(x) for x in dims), 1)
    chest, waist, hips = [dot(features, row) for row in SHAPE]
    chest, waist, hips = clip(chest, 50, 140), clip(waist, 60, 140), clip(hips, 70, 130)
    if waist > hips:
        shape = 1
    elif hips - chest > 5:
        shape = 2
    elif chest - hips > 5:
        shape = 4
    else:
        shape = 3 if hips - waist >= 20 else 5
    result["out_bs"] = shape
    return {k: shortest_float(v) if isinstance(v, float) else v for k, v in result.items()}
