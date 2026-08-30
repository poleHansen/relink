from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class SourceDraft:
    id: str
    source_type: str
    raw_content: str
    external_id: str | None
    uri: str | None
    metadata: dict[str, Any]
    created_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True)
class ObjectDraft:
    id: str
    subject_id: str
    kind: str
    namespace: str
    content: str
    source_id: str
    metadata: dict[str, Any]
    status: str = "active"
    created_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True)
class CaptureDraft:
    source: SourceDraft
    object: ObjectDraft


@dataclass(frozen=True)
class SourceRecord:
    id: str
    subject_id: str
    source_type: str
    external_id: str | None
    uri: str | None
    raw_content: str
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class ObjectRecord:
    id: str
    subject_id: str
    kind: str
    namespace: str
    content: str
    source_id: str
    metadata: dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime
    source: SourceRecord
    embedding_model: str | None = None


@dataclass(frozen=True)
class RelationDraft:
    subject_id: str
    source_object_id: str
    target_object_id: str
    relation_type: str
    confidence: float | None
    evidence_object_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class RelationRecord:
    id: str
    subject_id: str
    source_object_id: str
    target_object_id: str
    relation_type: str
    confidence: float | None
    evidence_object_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class AnalysisDraft:
    subject_id: str
    subject_object_ids: tuple[str, ...]
    question: str
    answer: str
    evidence_object_ids: tuple[str, ...]
    model_metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class AnalysisRecord:
    id: str
    subject_id: str
    subject_object_ids: tuple[str, ...]
    question: str
    answer: str
    evidence_object_ids: tuple[str, ...]
    model_metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class GoalDraft:
    subject_id: str
    title: str
    description: str | None
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class GoalRecord:
    id: str
    subject_id: str
    title: str
    description: str | None
    status: str
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


TASK_STATUSES = ("pending", "in_progress", "completed", "cancelled")


@dataclass(frozen=True)
class TaskDraft:
    subject_id: str
    goal_id: str | None
    title: str
    description: str | None
    status: str
    due_at: datetime | None
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class TaskRecord:
    id: str
    subject_id: str
    goal_id: str | None
    title: str
    description: str | None
    status: str
    due_at: datetime | None
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


ACTION_STATUSES = ("pending", "delivered", "suppressed", "failed")


@dataclass(frozen=True)
class ActionDraft:
    subject_id: str
    action_type: str
    payload: dict[str, Any]
    status: str
    pack_id: str
    workflow_id: str
    dedup_key: str
    scheduled_at: datetime | None
    executed_at: datetime | None
    failure_reason: str | None
    created_at: datetime


@dataclass(frozen=True)
class ActionRecord:
    id: str
    subject_id: str
    action_type: str
    payload: dict[str, Any]
    status: str
    pack_id: str
    workflow_id: str
    dedup_key: str
    scheduled_at: datetime | None
    executed_at: datetime | None
    failure_reason: str | None
    created_at: datetime


@dataclass(frozen=True)
class ScheduleDraft:
    subject_id: str
    pack_id: str
    workflow_id: str
    enabled: bool
    timezone: str
    schedule_rule: str
    quiet_hours: dict[str, Any]
    cooldown_seconds: int
    configuration: dict[str, Any]
    next_run_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class ScheduleRecord:
    id: str
    subject_id: str
    pack_id: str
    workflow_id: str
    enabled: bool
    timezone: str
    schedule_rule: str
    quiet_hours: dict[str, Any]
    cooldown_seconds: int
    configuration: dict[str, Any]
    next_run_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class SearchCandidate:
    object: ObjectRecord
    score: float
    reason: str


@dataclass(frozen=True)
class EmbeddingBackfillResult:
    attempted: int
    updated: int
    failed: int
