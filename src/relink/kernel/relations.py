from __future__ import annotations

from .models import ObjectRecord, RelationDraft, RelationRecord
from .ports import Clock, RelationRepository


def build_relation(
    *,
    subject_id: str,
    source_object_id: str,
    target_object_id: str,
    relation_type: str,
    confidence: float | None,
    evidence_object_id: str | None,
    clock: Clock,
) -> RelationDraft:
    if not subject_id.strip():
        raise ValueError("subject_id must not be empty")
    if not source_object_id.strip() or not target_object_id.strip():
        raise ValueError("relation object ids must not be empty")
    if source_object_id == target_object_id:
        raise ValueError("relation cannot point to the same object")
    if not relation_type.strip():
        raise ValueError("relation_type must not be empty")
    if confidence is not None and not 0 <= confidence <= 1:
        raise ValueError("confidence must be between 0 and 1")
    return RelationDraft(
        subject_id=subject_id,
        source_object_id=source_object_id,
        target_object_id=target_object_id,
        relation_type=relation_type.strip(),
        confidence=confidence,
        evidence_object_id=evidence_object_id,
        created_at=clock.now(),
    )


def persist_relation(
    repository: RelationRepository,
    draft: RelationDraft,
) -> RelationRecord:
    return repository.create_relation(draft)


def related_objects(
    repository: RelationRepository,
    *,
    subject_id: str,
    object_id: str,
    limit: int,
) -> list[tuple[RelationRecord, ObjectRecord]]:
    return list(repository.related(subject_id, object_id, max(1, min(limit, 50))))
