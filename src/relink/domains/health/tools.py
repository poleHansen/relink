from __future__ import annotations

from typing import Any, TypedDict

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from .workflows import (
    persist_health_check,
    persist_health_goal,
    persist_health_goal_update,
    persist_health_log,
)


class HealthResult(TypedDict):
    status: str
    object_ids: list[str]
    summary: Any
    sources: list[dict[str, Any]]
    next_actions: list[str]


def _error(summary: str) -> HealthResult:
    return {
        "status": "error",
        "object_ids": [],
        "summary": summary,
        "sources": [],
        "next_actions": [],
    }


def create_health_goal(
    engine: Engine,
    *,
    subject_id: str,
    title: str,
    profile: dict[str, Any],
    description: str | None = None,
) -> HealthResult:
    try:
        with engine.begin() as connection:
            goal_id = persist_health_goal(
                connection,
                subject_id=subject_id,
                title=title,
                profile=profile,
                description=description,
            )
        return {
            "status": "ok",
            "object_ids": [goal_id],
            "summary": title.strip(),
            "sources": [],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法创建健康目标，请检查数据库连接状态。")


def update_health_goal(
    engine: Engine,
    *,
    subject_id: str,
    goal_id: str,
    status: str | None = None,
    title: str | None = None,
) -> HealthResult:
    try:
        with engine.begin() as connection:
            persist_health_goal_update(
                connection,
                subject_id=subject_id,
                goal_id=goal_id,
                status=status,
                title=title,
            )
        return {
            "status": "ok",
            "object_ids": [goal_id],
            "summary": "健康目标已更新。",
            "sources": [],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法更新健康目标，请检查数据库连接状态。")


def log_health(
    engine: Engine,
    *,
    subject_id: str,
    content: str,
    log_type: str,
    logged_at: str,
    nutrition: dict[str, Any] | None = None,
    uncertainty: str | None = None,
) -> HealthResult:
    try:
        with engine.begin() as connection:
            object_id, source_id, source_type = persist_health_log(
                connection,
                subject_id=subject_id,
                content=content,
                log_type=log_type,
                logged_at=logged_at,
                nutrition=nutrition,
                uncertainty=uncertainty,
            )
        return {
            "status": "ok",
            "object_ids": [object_id],
            "summary": content.strip(),
            "sources": [
                {
                    "id": source_id,
                    "object_id": object_id,
                    "source_type": source_type,
                    "uri": None,
                }
            ],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法保存健康记录，请检查数据库连接状态。")


def health_check(
    engine: Engine,
    *,
    subject_id: str,
    goal_id: str,
    logged_at: str,
) -> HealthResult:
    try:
        with engine.begin() as connection:
            analysis_id, summary, sources, next_actions = persist_health_check(
                connection,
                subject_id=subject_id,
                goal_id=goal_id,
                logged_at=logged_at,
            )
        return {
            "status": "ok",
            "object_ids": [analysis_id],
            "summary": summary,
            "sources": [
                {
                    "id": source_id,
                    "object_id": object_id,
                    "source_type": source_type,
                    "uri": uri,
                }
                for object_id, source_id, source_type, uri in sources
            ],
            "next_actions": next_actions,
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法分析健康记录，请检查数据库连接状态。")
