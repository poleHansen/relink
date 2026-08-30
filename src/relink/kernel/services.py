from __future__ import annotations

import logging
from datetime import datetime, time
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .analysis import build_analysis, persist_analysis
from .models import (
    AnalysisRecord,
    ActionDraft,
    ActionRecord,
    ACTION_STATUSES,
    CaptureDraft,
    EmbeddingBackfillResult,
    GoalDraft,
    GoalRecord,
    ObjectRecord,
    RelationRecord,
    ScheduleDraft,
    ScheduleRecord,
    TASK_STATUSES,
    TaskDraft,
    TaskRecord,
)
from .objects import persist_capture
from .ports import (
    AnalysisRepository,
    ActionRepository,
    Clock,
    EmbeddingProvider,
    EmbeddingProviderError,
    GoalRepository,
    ObjectRepository,
    RelationRepository,
    SearchProvider,
    ScheduleRepository,
    TaskRepository,
)
from .relations import build_relation, persist_relation, related_objects
from .retrieval import RetrievalResult, keyword_search, merge_candidates, SearchCandidate
from .models import ObjectDraft, SourceDraft, utc_now


logger = logging.getLogger(__name__)


class SystemClock:
    def now(self):
        return utc_now()


class CognitiveKernel:
    """Domain-agnostic application service for cognitive data."""

    def __init__(
        self,
        *,
        objects: ObjectRepository | None,
        search: SearchProvider | None = None,
        relations: RelationRepository | None = None,
        analyses: AnalysisRepository | None = None,
        goals: GoalRepository | None = None,
        tasks: TaskRepository | None = None,
        actions: ActionRepository | None = None,
        schedules: ScheduleRepository | None = None,
        embeddings: EmbeddingProvider | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.objects = objects
        self.search_provider = search
        self.relation_repository = relations
        self.analysis_repository = analyses
        self.goal_repository = goals
        self.task_repository = tasks
        self.action_repository = actions
        self.schedule_repository = schedules
        self.embedding_provider = embeddings
        self.clock = clock or SystemClock()

    def capture(
        self,
        *,
        subject_id: str,
        content: str,
        kind: str,
        namespace: str,
        source_type: str,
        external_id: str | None = None,
        uri: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> CaptureDraft:
        if self.objects is None:
            raise RuntimeError("object repository is not configured")
        captured = build_capture(
            subject_id=subject_id,
            content=content,
            kind=kind,
            namespace=namespace,
            source_type=source_type,
            external_id=external_id,
            uri=uri,
            metadata=metadata,
        )
        persisted = persist_capture(self.objects, captured)
        if self.embedding_provider is None:
            return persisted
        try:
            self.objects.save_embedding(
                subject_id=subject_id,
                object_id=persisted.object.id,
                model=self.embedding_provider.model,
                embedding=self.embedding_provider.embed(persisted.object.content),
            )
        except EmbeddingProviderError:
            logger.warning(
                "embedding enrichment failed for object %s",
                persisted.object.id,
                exc_info=True,
            )
        return persisted

    def get(self, *, subject_id: str, object_id: str) -> ObjectRecord | None:
        if self.objects is None:
            raise RuntimeError("object repository is not configured")
        return self.objects.get_object(subject_id, object_id)

    def list_objects(
        self,
        *,
        subject_id: str,
        namespace: str | None = None,
        kinds: list[str] | tuple[str, ...] | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[ObjectRecord]:
        if self.objects is None:
            raise RuntimeError("object repository is not configured")
        return list(
            self.objects.list_objects(
                subject_id=subject_id,
                namespace=namespace,
                kinds=kinds,
                status=status,
                limit=max(1, min(limit, 200)),
            )
        )

    def backfill_embeddings(
        self,
        *,
        batch_size: int = 100,
    ) -> EmbeddingBackfillResult:
        if self.objects is None:
            raise RuntimeError("object repository is not configured")
        if self.embedding_provider is None:
            raise RuntimeError("embedding provider is not configured")

        after_id: str | None = None
        attempted = 0
        updated = 0
        failed = 0
        limit = max(1, min(batch_size, 500))
        while True:
            objects = list(
                self.objects.list_objects_requiring_embedding(
                    model=self.embedding_provider.model,
                    after_id=after_id,
                    limit=limit,
                )
            )
            if not objects:
                break
            for object_row in objects:
                attempted += 1
                try:
                    self.objects.save_embedding(
                        subject_id=object_row.subject_id,
                        object_id=object_row.id,
                        model=self.embedding_provider.model,
                        embedding=self.embedding_provider.embed(
                            object_row.content
                        ),
                    )
                except EmbeddingProviderError:
                    failed += 1
                    logger.warning(
                        "embedding backfill failed for object %s",
                        object_row.id,
                        exc_info=True,
                    )
                else:
                    updated += 1
            after_id = objects[-1].id
        return EmbeddingBackfillResult(
            attempted=attempted,
            updated=updated,
            failed=failed,
        )

    def search(
        self,
        *,
        subject_id: str,
        query: str,
        namespace: str | None = None,
        kind: str | None = None,
        status: str | None = None,
        limit: int = 10,
        include_related: bool = False,
    ) -> list[RetrievalResult]:
        if self.search_provider is None:
            raise RuntimeError("search provider is not configured")
        bounded_limit = max(1, min(limit, 50))
        results = keyword_search(
            self.search_provider,
            subject_id=subject_id,
            query=query,
            namespace=namespace,
            kind=kind,
            status=status,
            limit=bounded_limit,
        )
        semantic_candidates: list[SearchCandidate] = []
        if self.embedding_provider is not None:
            try:
                semantic_candidates = list(
                    self.search_provider.semantic(
                        subject_id=subject_id,
                        embedding=self.embedding_provider.embed(query),
                        model=self.embedding_provider.model,
                        namespace=namespace,
                        kind=kind,
                        status=status,
                        limit=bounded_limit,
                    )
                )
            except EmbeddingProviderError:
                logger.warning("semantic retrieval failed", exc_info=True)

        if not include_related or self.relation_repository is None:
            if not semantic_candidates:
                return results
            return merge_candidates(
                [
                    SearchCandidate(result.object, result.score, result.reason)
                    for result in results
                ],
                semantic_candidates,
                limit=bounded_limit,
            )

        related_candidates: list[SearchCandidate] = []
        for result in results:
            for _, object_row in related_objects(
                self.relation_repository,
                subject_id=subject_id,
                object_id=result.object.id,
                limit=bounded_limit,
            ):
                related_candidates.append(
                    SearchCandidate(
                        object=object_row,
                        score=result.score,
                        reason="related",
                    )
                )
        return merge_candidates(
            [
                SearchCandidate(result.object, result.score, result.reason)
                for result in results
            ],
            [*semantic_candidates, *related_candidates],
            limit=bounded_limit,
        )

    def relate(
        self,
        *,
        subject_id: str,
        source_object_id: str,
        target_object_id: str,
        relation_type: str,
        confidence: float | None = None,
        evidence_object_id: str | None = None,
    ) -> RelationRecord:
        if self.relation_repository is None:
            raise RuntimeError("relation repository is not configured")
        draft = build_relation(
            subject_id=subject_id,
            source_object_id=source_object_id,
            target_object_id=target_object_id,
            relation_type=relation_type,
            confidence=confidence,
            evidence_object_id=evidence_object_id,
            clock=self.clock,
        )
        return persist_relation(self.relation_repository, draft)

    def related(
        self,
        *,
        subject_id: str,
        object_id: str,
        limit: int = 10,
    ):
        if self.relation_repository is None:
            raise RuntimeError("relation repository is not configured")
        return related_objects(
            self.relation_repository,
            subject_id=subject_id,
            object_id=object_id,
            limit=limit,
        )

    def analyze(
        self,
        *,
        subject_id: str,
        subject_object_ids: list[str] | tuple[str, ...],
        question: str,
        answer: str,
        evidence_object_ids: list[str] | tuple[str, ...],
        model_metadata: dict[str, Any] | None = None,
    ) -> AnalysisRecord:
        if self.analysis_repository is None:
            raise RuntimeError("analysis repository is not configured")
        draft = build_analysis(
            subject_id=subject_id,
            subject_object_ids=subject_object_ids,
            question=question,
            answer=answer,
            evidence_object_ids=evidence_object_ids,
            model_metadata=model_metadata,
            clock=self.clock,
        )
        return persist_analysis(self.analysis_repository, draft)

    def create_goal(
        self,
        *,
        subject_id: str,
        title: str,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> GoalRecord:
        if self.goal_repository is None:
            raise RuntimeError("goal repository is not configured")
        normalized_title = title.strip()
        if not subject_id.strip():
            raise ValueError("subject_id must not be empty")
        if not normalized_title:
            raise ValueError("goal title must not be empty")
        draft = GoalDraft(
            subject_id=subject_id,
            title=normalized_title,
            description=description,
            metadata=dict(metadata or {}),
            created_at=self.clock.now(),
        )
        return self.goal_repository.save_goal(draft)

    def update_goal(
        self,
        *,
        subject_id: str,
        goal_id: str,
        status: str | None = None,
        title: str | None = None,
    ) -> GoalRecord:
        if self.goal_repository is None:
            raise RuntimeError("goal repository is not configured")
        updated = self.goal_repository.update_goal(
            subject_id=subject_id,
            goal_id=goal_id,
            status=status,
            title=title,
        )
        if updated is None:
            raise ValueError("goal not found or no update was supplied")
        return updated

    def get_goal(self, *, subject_id: str, goal_id: str) -> GoalRecord | None:
        if self.goal_repository is None:
            raise RuntimeError("goal repository is not configured")
        return self.goal_repository.get_goal(subject_id, goal_id)

    def create_task(
        self,
        *,
        subject_id: str,
        title: str,
        goal_id: str | None = None,
        description: str | None = None,
        status: str = "pending",
        due_at=None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskRecord:
        if self.task_repository is None:
            raise RuntimeError("task repository is not configured")
        if not subject_id.strip():
            raise ValueError("subject_id must not be empty")
        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("task title must not be empty")
        if status not in TASK_STATUSES:
            raise ValueError("task status is invalid")
        if goal_id is not None:
            if self.goal_repository is None:
                raise RuntimeError("goal repository is not configured")
            if self.goal_repository.get_goal(subject_id, goal_id) is None:
                raise ValueError("goal not found")
        if due_at is not None and due_at.utcoffset() is None:
            raise ValueError("due_at must be timezone-aware")
        draft = TaskDraft(
            subject_id=subject_id,
            goal_id=goal_id,
            title=normalized_title,
            description=description.strip() if description and description.strip() else None,
            status=status,
            due_at=due_at,
            metadata=dict(metadata or {}),
            created_at=self.clock.now(),
        )
        return self.task_repository.save_task(draft)

    def list_tasks(
        self,
        *,
        subject_id: str,
        goal_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[TaskRecord]:
        if self.task_repository is None:
            raise RuntimeError("task repository is not configured")
        if not subject_id.strip():
            raise ValueError("subject_id must not be empty")
        if status is not None and status not in TASK_STATUSES:
            raise ValueError("task status is invalid")
        return list(
            self.task_repository.list_tasks(
                subject_id=subject_id,
                goal_id=goal_id,
                status=status,
                limit=max(1, min(limit, 200)),
            )
        )

    def update_task(
        self,
        *,
        subject_id: str,
        task_id: str,
        status: str | None = None,
        title: str | None = None,
        description: str | None = None,
        due_at=None,
    ) -> TaskRecord:
        if self.task_repository is None:
            raise RuntimeError("task repository is not configured")
        if not subject_id.strip() or not task_id.strip():
            raise ValueError("subject_id and task_id must not be empty")
        if status is None and title is None and description is None and due_at is None:
            raise ValueError("task update must supply a field")
        if status is not None and status not in TASK_STATUSES:
            raise ValueError("task status is invalid")
        if title is not None and not title.strip():
            raise ValueError("task title must not be empty")
        if due_at is not None and due_at.utcoffset() is None:
            raise ValueError("due_at must be timezone-aware")
        updated = self.task_repository.update_task(
            subject_id=subject_id,
            task_id=task_id,
            status=status,
            title=title.strip() if title is not None else None,
            description=description.strip() if description is not None else None,
            due_at=due_at,
        )
        if updated is None:
            raise ValueError("task not found or no update was supplied")
        return updated

    def create_action(
        self,
        *,
        subject_id: str,
        action_type: str,
        pack_id: str,
        workflow_id: str,
        dedup_key: str,
        payload: dict[str, Any] | None = None,
        scheduled_at: datetime | None = None,
    ) -> ActionRecord:
        if self.action_repository is None:
            raise RuntimeError("action repository is not configured")
        normalized_subject = subject_id.strip()
        normalized_type = action_type.strip()
        normalized_pack = pack_id.strip()
        normalized_workflow = workflow_id.strip()
        normalized_dedup = dedup_key.strip()
        if not normalized_subject:
            raise ValueError("subject_id must not be empty")
        if not normalized_type:
            raise ValueError("action_type must not be empty")
        if not normalized_pack or not normalized_workflow:
            raise ValueError("pack_id and workflow_id must not be empty")
        if not normalized_dedup:
            raise ValueError("dedup_key must not be empty")
        if scheduled_at is not None and scheduled_at.utcoffset() is None:
            raise ValueError("scheduled_at must be timezone-aware")

        existing = self.action_repository.find_by_dedup_key(
            normalized_subject,
            normalized_dedup,
        )
        if existing is not None:
            return existing
        return self.action_repository.save_action(
            ActionDraft(
                subject_id=normalized_subject,
                action_type=normalized_type,
                payload=dict(payload or {}),
                status="pending",
                pack_id=normalized_pack,
                workflow_id=normalized_workflow,
                dedup_key=normalized_dedup,
                scheduled_at=scheduled_at,
                executed_at=None,
                failure_reason=None,
                created_at=self.clock.now(),
            )
        )

    def update_action(
        self,
        *,
        subject_id: str,
        action_id: str,
        status: str,
        failure_reason: str | None = None,
    ) -> ActionRecord:
        if self.action_repository is None:
            raise RuntimeError("action repository is not configured")
        if not subject_id.strip() or not action_id.strip():
            raise ValueError("subject_id and action_id must not be empty")
        if status not in ACTION_STATUSES:
            raise ValueError("action status is invalid")
        normalized_failure = (
            failure_reason.strip() if failure_reason is not None else None
        )
        if status == "failed" and not normalized_failure:
            raise ValueError("failure_reason is required for failed actions")
        updated = self.action_repository.update_action(
            subject_id=subject_id,
            action_id=action_id,
            status=status,
            executed_at=None if status == "pending" else self.clock.now(),
            failure_reason=normalized_failure,
        )
        if updated is None:
            raise ValueError("action not found")
        return updated

    def action_suppression_reason(
        self,
        *,
        subject_id: str,
        dedup_key: str,
        timezone_name: str,
        quiet_hours: dict[str, Any] | None = None,
        cooldown_seconds: int = 0,
        now: datetime | None = None,
    ) -> str | None:
        if self.action_repository is None:
            raise RuntimeError("action repository is not configured")
        if not subject_id.strip() or not dedup_key.strip():
            raise ValueError("subject_id and dedup_key must not be empty")
        normalized_timezone = _validate_timezone(timezone_name)
        normalized_quiet_hours = _normalize_quiet_hours(quiet_hours)
        _validate_cooldown(cooldown_seconds)
        current = now or self.clock.now()
        if current.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        local_time = current.astimezone(normalized_timezone).time()
        if _is_quiet_time(local_time, normalized_quiet_hours):
            return "quiet_hours"
        if cooldown_seconds:
            latest = self.action_repository.latest_for_dedup_key(
                subject_id,
                dedup_key,
            )
            if latest is not None and (
                current - latest.created_at
            ).total_seconds() < cooldown_seconds:
                return "cooldown"
        return None

    def create_schedule(
        self,
        *,
        subject_id: str,
        pack_id: str,
        workflow_id: str,
        timezone_name: str,
        schedule_rule: str,
        quiet_hours: dict[str, Any] | None = None,
        cooldown_seconds: int = 0,
        enabled: bool = True,
        configuration: dict[str, Any] | None = None,
        next_run_at: datetime | None = None,
    ) -> ScheduleRecord:
        if self.schedule_repository is None:
            raise RuntimeError("schedule repository is not configured")
        normalized_subject = subject_id.strip()
        normalized_pack = pack_id.strip()
        normalized_workflow = workflow_id.strip()
        normalized_rule = schedule_rule.strip()
        if not normalized_subject:
            raise ValueError("subject_id must not be empty")
        if not normalized_pack or not normalized_workflow:
            raise ValueError("pack_id and workflow_id must not be empty")
        if not normalized_rule:
            raise ValueError("schedule_rule must not be empty")
        _validate_timezone(timezone_name)
        normalized_quiet_hours = _normalize_quiet_hours(quiet_hours)
        _validate_cooldown(cooldown_seconds)
        if next_run_at is not None and next_run_at.utcoffset() is None:
            raise ValueError("next_run_at must be timezone-aware")
        return self.schedule_repository.save_schedule(
            ScheduleDraft(
                subject_id=normalized_subject,
                pack_id=normalized_pack,
                workflow_id=normalized_workflow,
                enabled=bool(enabled),
                timezone=timezone_name.strip(),
                schedule_rule=normalized_rule,
                quiet_hours=normalized_quiet_hours,
                cooldown_seconds=cooldown_seconds,
                configuration=dict(configuration or {}),
                next_run_at=next_run_at,
                created_at=self.clock.now(),
            )
        )

    def list_due_schedules(
        self,
        *,
        now: datetime | None = None,
    ) -> list[ScheduleRecord]:
        if self.schedule_repository is None:
            raise RuntimeError("schedule repository is not configured")
        current = now or self.clock.now()
        if current.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        return list(self.schedule_repository.list_due_schedules(current))

    def update_schedule(
        self,
        *,
        subject_id: str,
        schedule_id: str,
        enabled: bool | None = None,
        timezone_name: str | None = None,
        schedule_rule: str | None = None,
        quiet_hours: dict[str, Any] | None = None,
        cooldown_seconds: int | None = None,
        configuration: dict[str, Any] | None = None,
        next_run_at: datetime | None = None,
    ) -> ScheduleRecord:
        if self.schedule_repository is None:
            raise RuntimeError("schedule repository is not configured")
        if not subject_id.strip() or not schedule_id.strip():
            raise ValueError("subject_id and schedule_id must not be empty")
        if all(
            value is None
            for value in (
                enabled,
                timezone_name,
                schedule_rule,
                quiet_hours,
                cooldown_seconds,
                configuration,
                next_run_at,
            )
        ):
            raise ValueError("schedule update must supply a field")
        normalized_timezone = None
        if timezone_name is not None:
            _validate_timezone(timezone_name)
            normalized_timezone = timezone_name.strip()
        normalized_rule = schedule_rule.strip() if schedule_rule is not None else None
        if schedule_rule is not None and not normalized_rule:
            raise ValueError("schedule_rule must not be empty")
        normalized_quiet_hours = (
            _normalize_quiet_hours(quiet_hours)
            if quiet_hours is not None
            else None
        )
        if cooldown_seconds is not None:
            _validate_cooldown(cooldown_seconds)
        if next_run_at is not None and next_run_at.utcoffset() is None:
            raise ValueError("next_run_at must be timezone-aware")
        updated = self.schedule_repository.update_schedule(
            subject_id=subject_id,
            schedule_id=schedule_id,
            enabled=enabled,
            timezone=normalized_timezone,
            schedule_rule=normalized_rule,
            quiet_hours=normalized_quiet_hours,
            cooldown_seconds=cooldown_seconds,
            configuration=dict(configuration) if configuration is not None else None,
            next_run_at=next_run_at,
        )
        if updated is None:
            raise ValueError("schedule not found")
        return updated


def _validate_timezone(timezone_name: str) -> ZoneInfo:
    normalized = timezone_name.strip()
    if not normalized:
        raise ValueError("timezone must not be empty")
    try:
        return ZoneInfo(normalized)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("timezone is invalid") from exc


def _normalize_quiet_hours(
    quiet_hours: dict[str, Any] | None,
) -> dict[str, str]:
    if not quiet_hours:
        return {}
    if set(quiet_hours) != {"start", "end"}:
        raise ValueError("quiet_hours must contain start and end")
    normalized = {
        "start": str(quiet_hours["start"]).strip(),
        "end": str(quiet_hours["end"]).strip(),
    }
    for value in normalized.values():
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("quiet_hours must use HH:MM") from exc
    return normalized


def _validate_cooldown(cooldown_seconds: int) -> None:
    if (
        isinstance(cooldown_seconds, bool)
        or not isinstance(cooldown_seconds, int)
        or cooldown_seconds < 0
    ):
        raise ValueError("cooldown_seconds must be non-negative")


def _is_quiet_time(local_time: time, quiet_hours: dict[str, str]) -> bool:
    if not quiet_hours:
        return False
    start = datetime.strptime(quiet_hours["start"], "%H:%M").time()
    end = datetime.strptime(quiet_hours["end"], "%H:%M").time()
    if start < end:
        return start <= local_time < end
    return local_time >= start or local_time < end


def build_capture(
    *,
    subject_id: str,
    content: str,
    kind: str,
    namespace: str,
    source_type: str,
    external_id: str | None = None,
    uri: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> CaptureDraft:
    normalized_content = content.strip()
    if not normalized_content:
        raise ValueError("content must not be empty")

    source_id = str(uuid4())
    object_id = str(uuid4())
    source_metadata = dict(metadata or {})

    source = SourceDraft(
        id=source_id,
        source_type=source_type,
        raw_content=normalized_content,
        external_id=external_id,
        uri=uri,
        metadata=source_metadata,
    )
    object = ObjectDraft(
        id=object_id,
        subject_id=subject_id,
        kind=kind,
        namespace=namespace,
        content=normalized_content,
        source_id=source_id,
        metadata=dict(source_metadata),
    )
    return CaptureDraft(source=source, object=object)
