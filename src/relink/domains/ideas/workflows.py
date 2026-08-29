from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from relink.kernel.services import CognitiveKernel

from .models import EvidenceDraft
from .policy import build_idea_capture


def persist_idea_capture(
    kernel: CognitiveKernel,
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
    draft = build_idea_capture(
        subject_id=subject_id,
        content=content,
        summary=summary,
        tags=tags,
        uncertainty=uncertainty,
        external_id=external_id,
        uri=uri,
    )
    captured = kernel.capture(
        subject_id=subject_id,
        content=draft.object.content,
        kind=draft.object.kind,
        namespace=draft.object.namespace,
        source_type=draft.source.source_type,
        external_id=draft.source.external_id,
        uri=draft.source.uri,
        metadata=draft.object.metadata,
    )

    related_ids = list(dict.fromkeys(related_object_ids or []))
    for related_id in related_ids:
        if kernel.get(subject_id=subject_id, object_id=related_id) is None:
            raise ValueError(f"related idea not found: {related_id}")
        kernel.relate(
            subject_id=subject_id,
            source_object_id=captured.object.id,
            target_object_id=related_id,
            relation_type="related_to",
            confidence=0.5,
        )

    return captured.object.id, captured.source.id, captured.object.metadata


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
    kernel: CognitiveKernel,
    *,
    subject_id: str,
    idea_id: str,
    question: str,
    answer: str,
    evidence: Sequence[Mapping[str, Any]],
    next_actions: Sequence[str] | None = None,
    model_metadata: Mapping[str, Any] | None = None,
) -> tuple[str, list[tuple[str, str, str, str | None]], list[str]]:
    if not question.strip():
        raise ValueError("question must not be empty")
    if not answer.strip():
        raise ValueError("answer must not be empty")

    idea = kernel.get(subject_id=subject_id, object_id=idea_id)
    if idea is None or idea.kind != "idea":
        raise ValueError("idea not found")

    related_object_ids = list(
        dict.fromkeys(
            object_row.id
            for _, object_row in kernel.related(
                subject_id=subject_id,
                object_id=idea_id,
                limit=10,
            )
            if object_row.kind == "idea" and object_row.id != idea_id
        )
    )

    evidence_refs: list[tuple[str, str, str, str | None]] = []
    evidence_object_ids: list[str] = []
    for item in evidence:
        draft = _evidence_draft(item)
        captured = kernel.capture(
            subject_id=subject_id,
            content=draft.content,
            kind="idea_evidence",
            namespace="ideas",
            source_type=draft.source_type,
            external_id=draft.external_id,
            uri=draft.uri,
            metadata={
                **draft.metadata,
                "uncertainty": "external evidence captured from supplied research",
            },
        )
        evidence_object_ids.append(captured.object.id)
        evidence_refs.append(
            (
                captured.object.id,
                captured.source.id,
                captured.source.source_type,
                captured.source.uri,
            )
        )
        kernel.relate(
            subject_id=subject_id,
            source_object_id=idea_id,
            target_object_id=captured.object.id,
            relation_type="supported_by",
            confidence=draft.confidence,
            evidence_object_id=captured.object.id,
        )

    metadata = dict(model_metadata or {})
    metadata["related_object_ids"] = related_object_ids
    metadata["next_actions"] = list(next_actions or [])
    analysis = kernel.analyze(
        subject_id=subject_id,
        subject_object_ids=[idea_id, *related_object_ids],
        question=question.strip(),
        answer=answer.strip(),
        evidence_object_ids=evidence_object_ids,
        model_metadata=metadata,
    )
    return analysis.id, evidence_refs, list(next_actions or [])
