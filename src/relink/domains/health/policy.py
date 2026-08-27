from __future__ import annotations

from typing import Any, Mapping

from relink.kernel.models import CaptureDraft
from relink.kernel.services import build_capture


_LOG_TYPES = {"health_log", "meal_log", "exercise_log"}
_ACTIVITY_LEVELS = {"sedentary", "light", "moderate", "high"}
_NUTRITION_FIELDS = {"calories", "protein_g", "carbs_g", "fat_g"}
_NUTRITION_ALIASES = {"calories_kcal": "calories"}


def build_health_profile(
    *,
    age: int,
    sex: str,
    height_cm: float,
    weight_kg: float,
    activity_level: str,
    health_goal: str,
    dietary_constraints: list[str],
) -> dict[str, Any]:
    if age <= 0 or height_cm <= 0 or weight_kg <= 0:
        raise ValueError("age, height_cm, and weight_kg must be positive")
    normalized_sex = sex.strip().lower()
    normalized_activity = activity_level.strip().lower()
    normalized_goal = health_goal.strip().lower()
    if normalized_sex not in {"male", "female"}:
        raise ValueError("sex must be male or female for this estimate")
    if normalized_activity not in _ACTIVITY_LEVELS:
        raise ValueError("activity_level is invalid")
    if not normalized_goal:
        raise ValueError("health_goal must not be empty")
    return {
        "age": int(age),
        "sex": normalized_sex,
        "height_cm": float(height_cm),
        "weight_kg": float(weight_kg),
        "activity_level": normalized_activity,
        "health_goal": normalized_goal,
        "dietary_constraints": [
            constraint.strip()
            for constraint in dietary_constraints
            if constraint.strip()
        ],
    }


def build_health_log(
    *,
    subject_id: str,
    content: str,
    log_type: str,
    logged_at: str,
    nutrition: Mapping[str, Any] | None = None,
    uncertainty: str | None = None,
) -> CaptureDraft:
    normalized_log_type = log_type.strip().lower()
    if normalized_log_type not in _LOG_TYPES:
        raise ValueError("log_type must be health_log, meal_log, or exercise_log")
    if not logged_at.strip():
        raise ValueError("logged_at must not be empty")

    metadata = {
        "logged_at": logged_at.strip(),
        "nutrition": normalize_nutrition(nutrition),
        "uncertainty": (uncertainty or "").strip() or "quantities_not_provided",
    }
    return build_capture(
        subject_id=subject_id,
        content=content,
        kind=normalized_log_type,
        namespace="health",
        source_type="message",
        metadata=metadata,
    )


def normalize_nutrition(
    nutrition: Mapping[str, Any] | None,
    *,
    reject_unknown: bool = True,
) -> dict[str, float]:
    normalized: dict[str, float] = {}
    for key, value in (nutrition or {}).items():
        canonical_key = _NUTRITION_ALIASES.get(key, key)
        if canonical_key not in _NUTRITION_FIELDS:
            if reject_unknown:
                raise ValueError(f"unsupported nutrition field: {key}")
            continue
        if canonical_key in normalized:
            raise ValueError(f"duplicate nutrition field: {canonical_key}")
        number = float(value)
        if number < 0:
            raise ValueError("nutrition values must not be negative")
        normalized[canonical_key] = number
    return normalized
