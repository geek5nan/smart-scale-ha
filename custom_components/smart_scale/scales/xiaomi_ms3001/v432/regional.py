"""Reconcile limb/trunk estimates with the whole-body muscle and fat masses."""


def clip(x, low, high):
    return min(max(x, low), high)


def balance_pair(left, right):
    total = left + right
    if left / total > 0.6:
        return total * 0.6, total * 0.4
    if left / total < 0.4:
        return total * 0.4, total * 0.6
    return left, right


def masses(total, estimates, fat):
    if fat and 0.6 <= total <= 0.8:
        return [0.1, 0.1, 0.1, 0.1, 0.2]
    if fat and 0.8 < total <= 2:
        return [total * 0.1 / 0.9] * 4 + [total * 0.4 / 0.9]
    if fat:
        arm_base, leg_base = total * 0.07, total * 0.16
        arm_range = (arm_base * 0.3, arm_base * 1.8)
        leg_range = (leg_base * 0.625, leg_base * 1.8)
    else:
        arm_base, leg_base = total * 0.05, total * 0.17
        arm_range = (arm_base * 0.5, arm_base * 1.5)
        leg_range = (leg_base * 0.59, leg_base * 1.5)
    left_arm, right_arm = balance_pair(*(clip(x, *arm_range) for x in estimates[:2]))
    left_leg, right_leg = balance_pair(*(clip(x, *leg_range) for x in estimates[2:4]))
    trunk = clip(estimates[4], total * 0.5 * 0.7, total * 0.5 * 1.2)
    arms, legs = left_arm + right_arm, left_leg + right_leg
    limbs = legs + arms
    if legs / arms > 4:
        arm_share, leg_share = 0.2, 0.8
    elif legs / arms < (1 if fat else 2):
        arm_share, leg_share = (0.5, 0.5) if fat else (1 / 3, 2 / 3)
    else:
        arm_share = leg_share = None
    if arm_share is not None:
        left_arm, right_arm = [v * (limbs * arm_share) / arms for v in (left_arm, right_arm)]
        left_leg, right_leg = [v * (limbs * leg_share) / legs for v in (left_leg, right_leg)]
    result = [left_arm, right_arm, left_leg, right_leg, trunk]
    summed = left_arm + right_arm + left_leg + right_leg + trunk
    omitted = clip(1 - summed / total, 0.05, 0.1)
    low, high = (0.2, 5) if fat else (1, 10)
    if omitted * total < low:
        omitted = low / total
    elif omitted * total > high:
        omitted = high / total
    return [x * ((1 - omitted) * total / summed) for x in result]


def regional(model, tenth, sex, total, standard_weight, fat=False):
    if fat:
        names = ("lafm", "rafm", "llfm", "rlfm", "tfm")
        norms = (0.009, 0.0258, 0.0633) if sex else (0.0167, 0.0428, 0.0939)
        bounds = ((0.1, 13), (0.1, 24), (0.2, 54))
    else:
        names = ("lam", "ram", "llm", "rlm", "tm")
        norms = (0.0482, 0.134, 0.3842) if sex else (0.0372, 0.1175, 0.3368)
        bounds = ((0.1, 14), (0.3, 39), (1, 94))
    estimate = [tenth(model(name)) for name in names]
    values = masses(total, estimate, fat)
    result = {}
    for i, (key, value) in enumerate(zip(names, values)):
        group = i // 2
        kg = float(clip(tenth(value), *bounds[group]))
        percentage = tenth(kg / (standard_weight * norms[group]) * 100)
        if fat:
            low, high = 80, 160
        elif group == 0:
            low, high = (90 if sex else 80), 120
        else:
            low, high = 90, 110
        result["out_" + key] = kg
        result["out_" + key + "_p"] = percentage
        result["out_" + key + "_s"] = -1 if percentage < low else int(percentage > high)
    return result
