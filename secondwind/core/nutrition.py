"""Nutrition estimates (docs/methods.md): daily energy and macronutrients from the profile and the
last week's training, and fuelling during exercise. General sports-nutrition guidance (ACSM / IOC
consensus), not a medical or individual diet prescription.
"""

from __future__ import annotations

from dataclasses import dataclass

ACTIVITY_FACTOR = 1.2           # daily life without training ("sedentary" in Mifflin-St Jeor use)
PROTEIN_G_PER_KG = (1.2, 2.0)
# average training hours per day over the last 7 days -> carbohydrate g/kg/day
CARBS_BANDS = [(0.75, (3, 5)), (1.5, (5, 7)), (float("inf"), (6, 10))]
NEEDED = ("age", "weight_kg", "height_cm", "sex")


def missing(profile: dict) -> list[str]:
    return [f for f in NEEDED if not profile.get(f)]


def bmr(profile: dict) -> float | None:
    """Mifflin-St Jeor resting energy, kcal/day; None without age, weight, height and sex."""
    if missing(profile) or profile["sex"] not in ("male", "female"):
        return None
    base = 10 * profile["weight_kg"] + 6.25 * profile["height_cm"] - 5 * profile["age"]
    return base + (5 if profile["sex"] == "male" else -161)


@dataclass
class Daily:
    bmr: float
    base_kcal: float                 # bmr x ACTIVITY_FACTOR
    exercise_kcal_day: float          # average over the last 7 days, from the watch
    kcal: float
    carbs_g_per_kg: tuple[float, float]
    protein_g_per_kg: tuple[float, float]
    weight_kg: float


def daily(profile: dict, exercise_kcal_7d: float, training_h_7d: float) -> Daily | None:
    b = bmr(profile)
    if b is None:
        return None
    per_day_h = (training_h_7d or 0) / 7
    carbs = next(band for limit, band in CARBS_BANDS if per_day_h < limit)
    exercise = (exercise_kcal_7d or 0) / 7
    return Daily(b, b * ACTIVITY_FACTOR, exercise, b * ACTIVITY_FACTOR + exercise, carbs, PROTEIN_G_PER_KG,
                 float(profile["weight_kg"]))


# During exercise, by duration.
DURING = {
    "short": {"carbs_g_h": None, "note": "under 1 h"},
    "medium": {"carbs_g_h": (30, 60), "note": "1-2.5 h"},
    "long": {"carbs_g_h": (60, 90), "note": "over 2.5 h, glucose and fructose mixed"},
}
FLUID_ML_H = (400, 800)
SODIUM_MG_H = (300, 600)


def during_band(hours: float) -> str:
    return "short" if hours < 1 else "medium" if hours <= 2.5 else "long"


def note(profile: dict, exercise_kcal_7d: float, training_h_7d: float) -> str | None:
    """For the athlete note handed to the model."""
    d = daily(profile, exercise_kcal_7d, training_h_7d)
    if d is None:
        return None
    w = d.weight_kg
    return (f"Estimated daily needs (Second Wind, Mifflin-St Jeor x {ACTIVITY_FACTOR} + the watch's training "
            f"energy over 7 days): about {d.kcal:.0f} kcal (BMR {d.bmr:.0f}, training {d.exercise_kcal_day:.0f}/day); "
            f"carbohydrate {d.carbs_g_per_kg[0]}-{d.carbs_g_per_kg[1]} g/kg ({w * d.carbs_g_per_kg[0]:.0f}-"
            f"{w * d.carbs_g_per_kg[1]:.0f} g), protein {d.protein_g_per_kg[0]}-{d.protein_g_per_kg[1]} g/kg.")
