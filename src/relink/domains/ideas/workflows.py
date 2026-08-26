from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Connection

from relink.kernel.services import build_capture
from relink.storage.models import CognitiveObject
from relink.storage.repositories import (
    save_analysis,
    save_capture,
    save_relation,
)

from .models import EvidenceDraft
from .policy import build_idea_capture


def persist_idea_capture(
    connection: Connection,
    *,
    subject_id: str,
    content: str,
    summary: str | None = None,
    tags: Sequence[str] | None = None,
    uncertainty: str | None = None,
    external_id: str | None = None,
    uri: str | None = None,
    related_object_ids: Sequence[str] | None = None,
) -> tuple[str, str, dict[str, Any]]:
    captured = build_idea_capture(
        subject_id=subject_id,
        content=content,
        summary=summary,
        tags=tags,
        uncertainty=uncertainty,
        external_id=external_id,
        uri=uri,
    )
    save_capture(connection, captured)

    related_ids = list(dict.fromkeys(related_object_ids or []))
    if related_ids:
        existing_ids = set(
            connection.execute(
                select(CognitiveObject.id).where(
                    CognitiveObject.subject_id == subject_id,
                    CognitiveObject.id.in_(related_ids),
                )
            ).scalars()
        )
        missing_ids = [object_id for object_id in related_ids if object_id not in existing_ids]
        if missing_ids:
            raise ValueError(f"related idea not found: {missing_ids[0]}")
        for related_id in related_ids:
            save_relation(
                connection,
                subject_id=subject_id,
                source_object_id=captured.object.id,
                target_object_id=related_id,
                relation_type="related_to",
                confidence=0.5,
            )

    return (
        captured.object.id,
        captured.source.id,
        captured.object.metadata,
    )


def _evidence_draft(item: Mapping[str, Any]) -> EvidenceDraft:
    content = str(item.get("content", "")).strip()
    if not content:
        raise ValueError("evidence content must not be empty")
    confidence = item.get("confidence")
    return EvidenceDraft(
        content=content,
        source_type=str(item.get("source_type", "web")),
        external_id=item.get("external_id"),
        uri=item.get("uri"),
        metadata=dict(item.get("metadata") or {}),
        confidence=float(confidence) if confidence is not None else None,
    )


def persist_idea_feasibility(
    connection: Connection,
    *,
    subject_id: str,
    idea_id: str,
    question: str,
    answer: str,
    evidence: Sequence[Mapping[str, Any]],
    next_actions: Sequence[str] | None = None,
    model_metadata: Mapping[str, Any] | None = None,
) -> tuple[str, list[tuple[str, str, str | None]], list[str]]:
    if not question.strip():
        raise ValueError("question must not be empty")
    if not answer.strip():
        raise ValueError("answer must not be empty")

    idea_exists = connection.execute(
        select(CognitiveObject.id).where(
            CognitiveObject.id == idea_id,
            CognitiveObject.subject_id == subject_id,
            CognitiveObject.kind == "idea",
        )
    ).scalar_one_or_none()
    if idea_exists is None:
        raise ValueError("idea not found")

    evidence_refs: list[tuple[str, str, str, str | None]] = []
    evidence_object_ids: list[str] = []
    for item in evidence:
        draft = _evidence_draft(item)
        evidence_capture = build_capture(
            subject_id=subject_id,
            content=draft.content,
            kind="idea_evidence",
            namespace="ideas",
            external_id=draft.external_id,
            uri=draft.uri,
            source_type=draft.source_type,
            metadata={
                **draft.metadata,
                "uncertainty": "external evidence captured from supplied research",
            },
        )
        save_capture(connection, evidence_capture)
        evidence_object_ids.append(evidence_capture.object.id)
        evidence_refs.append(
            (
                evidence_capture.object.id,
                evidence_capture.source.id,
                evidence_capture.source.source_type,
                evidence_capture.source.uri,
            )
        )
        save_relation(
            connection,
            subject_id=subject_id,
            source_object_id=idea_id,
            target_object_id=evidence_capture.object.id,
            relation_type="supported_by",
            confidence=draft.confidence,
            evidence_object_id=evidence_capture.object.id,
        )

    metadata = dict(model_metadata or {})
    metadata["next_actions"] = list(next_actions or [])
    analysis_id = save_analysis(
        connection,
        subject_id=subject_id,
        subject_object_ids=[idea_id],
        question=question.strip(),
        answer=answer.strip(),
        evidence_object_ids=evidence_object_ids,
        model_metadata=metadata,
    )
    return analysis_id, evidence_refs, list(next_actions or [])
