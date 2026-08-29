from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from relink.kernel.services import CognitiveKernel

from .policy import build_health_log, build_health_profile, normalize_nutrition


_ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "high": 1.725,
}


def persist_health_goal(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    title: str,
    profile: Mapping[str, Any],
    description: str | None = None,
) -> str:
    normalized_profile = build_health_profile(**dict(profile))
    goal = kernel.create_goal(
        subject_id=subject_id,
        title=title,
        description=description,
        metadata={"domain": "health", "profile": normalized_profile},
    )
    return goal.id


def persist_health_goal_update(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    goal_id: str,
    status: str | None = None,
    title: str | None = None,
) -> None:
    try:
        kernel.update_goal(
            subject_id=subject_id,
            goal_id=goal_id,
            status=status,
            title=title,
        )
    except ValueError as exc:
        raise ValueError("health goal not found or no update was supplied") from exc


def persist_health_log(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    content: str,
    log_type: str,
    logged_at: str,
    nutrition: Mapping[str, Any] | None = None,
    uncertainty: str | None = None,
) -> tuple[str, str, str]:
    draft = build_health_log(
        subject_id=subject_id,
        content=content,
        log_type=log_type,
        logged_at=logged_at,
        nutrition=nutrition,
        uncertainty=uncertainty,
    )
    captured = kernel.capture(
        subject_id=subject_id,
        content=draft.object.content,
        kind=draft.object.kind,
        namespace=draft.object.namespace,
        source_type=draft.source.source_type,
        metadata=draft.object.metadata,
    )
    return captured.object.id, captured.source.id, captured.source.source_type


def _nutrition_targets(profile: Mapping[str, Any]) -> tuple[dict[str, float], list[str]]:
    age = float(profile["age"])
    height = float(profile["height_cm"])
    weight = float(profile["weight_kg"])
    if profile["sex"] == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    maintenance = bmr * _ACTIVITY_FACTORS[profile["activity_level"]]
    goal = str(profile["health_goal"]).lower()
    adjustment = -500 if goal in {"fat_loss", "减脂"} else 300 if goal in {"gain", "增肌"} else 0
    return (
        {
            "calories": round(max(maintenance + adjustment, 1200), 1),
            "protein_g": round(weight * 1.6, 1),
        },
        [
            "热量目标基于用户提供的年龄、性别、身高、体重和活动水平估算。",
            "蛋白质目标使用体重乘以 1.6 的工程估算值。",
            "结果只反映已记录的营养字段，不构成医疗诊断或治疗建议。",
        ],
    )


def persist_health_check(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    goal_id: str,
    logged_at: str,
) -> tuple[str, dict[str, Any], list[tuple[str, str, str, str | None]], list[str]]:
    goal = kernel.get_goal(subject_id=subject_id, goal_id=goal_id)
    if goal is None or goal.metadata.get("domain") != "health":
        raise ValueError("health goal not found")
    profile = goal.metadata["profile"]
    targets, assumptions = _nutrition_targets(profile)

    logs = kernel.list_objects(
        subject_id=subject_id,
        namespace="health",
        kinds=("health_log", "meal_log", "exercise_log"),
        limit=200,
    )
    totals = {
        "calories": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
    }
    log_ids: list[str] = []
    sources: list[tuple[str, str, str, str | None]] = []
    for log in logs:
        if log.metadata.get("logged_at") != logged_at:
            continue
        log_ids.append(log.id)
        nutrition = normalize_nutrition(
            log.metadata.get("nutrition", {}),
            reject_unknown=False,
        )
        for key in totals:
            if nutrition.get(key) is not None:
                totals[key] += float(nutrition[key])
        sources.append(
            (
                log.id,
                log.source.id,
                log.source.source_type,
                log.source.uri,
            )
        )

    totals = {key: round(value, 1) for key, value in totals.items()}
    next_actions: list[str] = []
    if not log_ids:
        next_actions.append("今天还没有可分析的饮食或运动记录。")
    if totals["protein_g"] < targets["protein_g"]:
        next_actions.append(
            f"按当前估算还差约 {round(targets['protein_g'] - totals['protein_g'], 1)}g 蛋白质。"
        )
    if totals["calories"] < targets["calories"] * 0.8:
        next_actions.append("当前记录的能量低于估算目标的 80%，请先确认是否漏记。")

    summary = {
        "date": logged_at,
        "totals": totals,
        "targets": targets,
        "assumptions": assumptions,
    }
    analysis = kernel.analyze(
        subject_id=subject_id,
        subject_object_ids=log_ids or [goal.id],
        question=f"分析 {logged_at} 的健康记录",
        answer=str(summary),
        evidence_object_ids=log_ids,
        model_metadata={
            "summary": summary,
            "assumptions": assumptions,
        },
    )
    return analysis.id, summary, sources, next_actions
