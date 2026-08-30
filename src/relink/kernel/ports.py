from __future__ import annotations

from datetime import datetime
from typing import Protocol, Sequence

from .models import (
    AnalysisDraft,
    AnalysisRecord,
    ActionDraft,
    ActionRecord,
    CaptureDraft,
    GoalDraft,
    GoalRecord,
    ObjectRecord,
    RelationDraft,
    RelationRecord,
    SearchCandidate,
    ScheduleDraft,
    ScheduleRecord,
    SourceRecord,
    TaskDraft,
    TaskRecord,
)


class Clock(Protocol):
    def now(self) -> datetime:
        ...


class EmbeddingProviderError(RuntimeError):
    """An embedding provider or persistence adapter failed."""


class EmbeddingProvider(Protocol):
    model: str

    def embed(self, text: str) -> Sequence[float]:
        ...


class SourceRepository(Protocol):
    def get_source(self, subject_id: str, source_id: str) -> SourceRecord | None:
        ...


class ObjectRepository(Protocol):
    def save_capture(self, captured: CaptureDraft) -> None:
        ...

    def get_object(self, subject_id: str, object_id: str) -> ObjectRecord | None:
        ...

    def save_embedding(
        self,
        *,
        subject_id: str,
        object_id: str,
        model: str,
        embedding: Sequence[float],
    ) -> None:
        ...

    def list_objects(
        self,
        *,
        subject_id: str,
        namespace: str | None,
        kinds: Sequence[str] | None,
        status: str | None,
        limit: int,
    ) -> Sequence[ObjectRecord]:
        ...

    def list_objects_requiring_embedding(
        self,
        *,
        model: str,
        after_id: str | None,
        limit: int,
    ) -> Sequence[ObjectRecord]:
        ...


class RelationRepository(Protocol):
    def create_relation(self, draft: RelationDraft) -> RelationRecord:
        ...

    def related(
        self,
        subject_id: str,
        object_id: str,
        limit: int,
    ) -> Sequence[tuple[RelationRecord, ObjectRecord]]:
        ...


class AnalysisRepository(Protocol):
    def save_analysis(self, draft: AnalysisDraft) -> AnalysisRecord:
        ...


class GoalRepository(Protocol):
    def save_goal(self, draft: GoalDraft) -> GoalRecord:
        ...

    def update_goal(
        self,
        *,
        subject_id: str,
        goal_id: str,
        status: str | None,
        title: str | None,
    ) -> GoalRecord | None:
        ...

    def get_goal(self, subject_id: str, goal_id: str) -> GoalRecord | None:
        ...


class TaskRepository(Protocol):
    def save_task(self, draft: TaskDraft) -> TaskRecord:
        ...

    def list_tasks(
        self,
        *,
        subject_id: str,
        goal_id: str | None,
        status: str | None,
        limit: int,
    ) -> Sequence[TaskRecord]:
        ...

    def update_task(
        self,
        *,
        subject_id: str,
        task_id: str,
        status: str | None,
        title: str | None,
        description: str | None,
        due_at: datetime | None,
    ) -> TaskRecord | None:
        ...


class ActionRepository(Protocol):
    def find_by_dedup_key(
        self,
        subject_id: str,
        dedup_key: str,
    ) -> ActionRecord | None:
        ...

    def latest_for_dedup_key(
        self,
        subject_id: str,
        dedup_key: str,
    ) -> ActionRecord | None:
        ...

    def save_action(self, draft: ActionDraft) -> ActionRecord:
        ...

    def update_action(
        self,
        *,
        subject_id: str,
        action_id: str,
        status: str,
        executed_at: datetime | None,
        failure_reason: str | None,
    ) -> ActionRecord | None:
        ...


class ScheduleRepository(Protocol):
    def save_schedule(self, draft: ScheduleDraft) -> ScheduleRecord:
        ...

    def list_due_schedules(self, now: datetime) -> Sequence[ScheduleRecord]:
        ...

    def update_schedule(
        self,
        *,
        subject_id: str,
        schedule_id: str,
        enabled: bool | None,
        timezone: str | None,
        schedule_rule: str | None,
        quiet_hours: dict[str, Any] | None,
        cooldown_seconds: int | None,
        configuration: dict[str, Any] | None,
        next_run_at: datetime | None,
    ) -> ScheduleRecord | None:
        ...


class SearchProvider(Protocol):
    def keyword(
        self,
        *,
        subject_id: str,
        query: str,
        namespace: str | None,
        kind: str | None,
        status: str | None,
        limit: int,
    ) -> Sequence[SearchCandidate]:
        ...

    def semantic(
        self,
        *,
        subject_id: str,
        embedding: Sequence[float],
        model: str,
        namespace: str | None,
        kind: str | None,
        status: str | None,
        limit: int,
    ) -> Sequence[SearchCandidate]:
        ...
