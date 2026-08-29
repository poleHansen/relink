from __future__ import annotations

from typing import Any, TypedDict

from relink.kernel.services import CognitiveKernel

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
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    content: str,
    summary: str | None = None,
    tags: list[str] | None = None,
    uncertainty: str | None = None,
    related_object_ids: list[str] | None = None,
) -> IdeaResult:
    try:
        object_id, source_id, metadata = persist_idea_capture(
            kernel,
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
            "sources": [_source_reference(source_id, object_id, "message", None)],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error(str(exc))
    except RuntimeError:
        return _error("无法保存想法，请检查数据库连接状态。")


def analyze_idea_feasibility(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    idea_id: str,
    question: str,
    answer: str,
    evidence: list[dict[str, Any]],
    next_actions: list[str] | None = None,
) -> IdeaResult:
    try:
        analysis_id, evidence_refs, actions = persist_idea_feasibility(
            kernel,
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
                _source_reference(source_id, object_id, source_type, uri)
                for object_id, source_id, source_type, uri in evidence_refs
            ],
            "next_actions": actions,
        }
    except ValueError as exc:
        return _error(str(exc))
    except RuntimeError:
        return _error("无法保存可行性分析，请检查数据库连接状态。")


def related_ideas(
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    object_id: str,
    limit: int = 10,
) -> IdeaResult:
    try:
        related = [
            object_row
            for _, object_row in kernel.related(
                subject_id=subject_id,
                object_id=object_id,
                limit=max(1, min(limit, 50)),
            )
            if object_row.kind == "idea"
        ]
        if not related:
            return _error("没有找到相关想法。")
        return {
            "status": "ok",
            "object_ids": [object_row.id for object_row in related],
            "summary": "\n".join(
                f"[{object_row.kind}] {object_row.content}" for object_row in related
            ),
            "sources": [
                _source_reference(
                    object_row.source.id,
                    object_row.id,
                    object_row.source.source_type,
                    object_row.source.uri,
                )
                for object_row in related
            ],
            "next_actions": [],
        }
    except RuntimeError:
        return _error("无法读取相关想法，请检查数据库连接状态。")
