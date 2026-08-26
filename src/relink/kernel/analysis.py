from __future__ import annotations

from typing import Any, Sequence

from .models import AnalysisDraft, AnalysisRecord
from .ports import AnalysisRepository, Clock


def build_analysis(
    *,
    subject_id: str,
    subject_object_ids: Sequence[str],
    question: str,
    answer: str,
    evidence_object_ids: Sequence[str],
    model_metadata: dict[str, Any] | None,
    clock: Clock,
) -> AnalysisDraft:
    if not subject_id.strip():
        raise ValueError("subject_id must not be empty")
    normalized_subject_ids = tuple(
        object_id.strip() for object_id in subject_object_ids if object_id.strip()
    )
    normalized_evidence_ids = tuple(
        object_id.strip()
        for object_id in evidence_object_ids
        if object_id.strip()
    )
    if not normalized_subject_ids:
        raise ValueError("subject_object_ids must not be empty")
    if not question.strip():
        raise ValueError("question must not be empty")
    if not answer.strip():
        raise ValueError("answer must not be empty")
    return AnalysisDraft(
        subject_id=subject_id,
        subject_object_ids=normalized_subject_ids,
        question=question.strip(),
        answer=answer.strip(),
        evidence_object_ids=normalized_evidence_ids,
        model_metadata=dict(model_metadata or {}),
        created_at=clock.now(),
    )


def persist_analysis(
    repository: AnalysisRepository,
    draft: AnalysisDraft,
) -> AnalysisRecord:
    return repository.save_analysis(draft)
