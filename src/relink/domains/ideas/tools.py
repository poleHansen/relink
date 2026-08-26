from __future__ import annotations

from typing import Any, TypedDict

from sqlalchemy import or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from relink.storage.models import CognitiveObject, Relation, Source

from .workflows import persist_idea_capture, persist_idea_feasibility


class IdeaResult(TypedDict):
    status: str
    object_ids: list[str]
    summary: str
    sources: list[dict[str, Any]]
    next_actions: list[str]


def _error(summary: str) -> IdeaResult:
    return {
        "status": "error",
        "object_ids": [],
        "summary": summary,
        "sources": [],
        "next_actions": [],
    }


def _source_reference(
    source_id: str,
    object_id: str,
    source_type: str,
    uri: str | None,
) -> dict[str, Any]:
    return {
        "id": source_id,
        "object_id": object_id,
        "source_type": source_type,
        "uri": uri,
    }


def capture_idea(
    engine: Engine,
    *,
    subject_id: str,
    content: str,
    summary: str | None = None,
    tags: list[str] | None = None,
    uncertainty: str | None = None,
    related_object_ids: list[str] | None = None,
) -> IdeaResult:
    try:
        with engine.begin() as connection:
            object_id, source_id, metadata = persist_idea_capture(
                connection,
                subject_id=subject_id,
                content=content,
                summary=summary,
                tags=tags,
                uncertainty=uncertainty,
                related_object_ids=related_object_ids,
            )
        return {
            "status": "ok",
            "object_ids": [object_id],
            "summary": str(metadata["summary"]),
            "sources": [
                _source_reference(source_id, object_id, "message", None)
            ],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法保存想法，请检查数据库连接状态。")


def analyze_idea_feasibility(
    engine: Engine,
    *,
    subject_id: str,
    idea_id: str,
    question: str,
    answer: str,
    evidence: list[dict[str, Any]],
    next_actions: list[str] | None = None,
) -> IdeaResult:
    try:
        with engine.begin() as connection:
            analysis_id, evidence_refs, actions = persist_idea_feasibility(
                connection,
                subject_id=subject_id,
                idea_id=idea_id,
                question=question,
                answer=answer,
                evidence=evidence,
                next_actions=next_actions,
            )
        return {
            "status": "ok",
            "object_ids": [analysis_id],
            "summary": answer.strip(),
            "sources": [
                _source_reference(object_id, source_id, source_type, uri)
                for object_id, source_id, source_type, uri in evidence_refs
            ],
            "next_actions": actions,
        }
    except ValueError as exc:
        return _error(str(exc))
    except SQLAlchemyError:
        return _error("无法保存可行性分析，请检查数据库连接状态。")


def related_ideas(
    engine: Engine,
    *,
    subject_id: str,
    object_id: str,
    limit: int = 10,
) -> IdeaResult:
    try:
        with Session(engine) as session:
            relation_rows = list(
                session.scalars(
                    select(Relation)
                    .where(
                        Relation.subject_id == subject_id,
                        or_(
                            Relation.source_object_id == object_id,
                            Relation.target_object_id == object_id,
                        ),
                    )
                    .order_by(Relation.created_at.desc())
                    .limit(max(1, min(limit, 50)))
                )
            )
            related_ids = [
                (
                    relation.target_object_id
                    if relation.source_object_id == object_id
                    else relation.source_object_id
                )
                for relation in relation_rows
            ]
            if not related_ids:
                return _error("没有找到相关想法。")
            rows = list(
                session.execute(
                    select(CognitiveObject, Source)
                    .join(Source, CognitiveObject.source_id == Source.id)
                    .where(
                        CognitiveObject.subject_id == subject_id,
                        CognitiveObject.kind == "idea",
                        CognitiveObject.id.in_(related_ids),
                    )
                ).all()
            )
        rows_by_id = {
            object_row.id: (object_row, source_row)
            for object_row, source_row in rows
        }
        ordered_rows = [
            rows_by_id[related_id]
            for related_id in related_ids
            if related_id in rows_by_id
        ]
        return {
            "status": "ok",
            "object_ids": [object_row.id for object_row, _ in ordered_rows],
            "summary": "\n".join(
                f"[{object_row.kind}] {object_row.content}"
                for object_row, _ in ordered_rows
            ),
            "sources": [
                _source_reference(
                    source_row.id,
                    object_row.id,
                    source_row.source_type,
                    source_row.uri,
                )
                for object_row, source_row in ordered_rows
            ],
            "next_actions": [],
        }
    except SQLAlchemyError:
        return _error("无法读取相关想法，请检查数据库连接状态。")
