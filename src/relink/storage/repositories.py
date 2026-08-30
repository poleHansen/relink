from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator, Sequence
from uuid import uuid4

from sqlalchemy import func, insert, inspect, or_, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from relink.kernel.models import ActionDraft, ActionRecord, CaptureDraft
from relink.kernel.ports import EmbeddingProviderError
from relink.kernel.models import (
    AnalysisDraft,
    AnalysisRecord,
    ObjectRecord,
    GoalDraft,
    GoalRecord,
    RelationDraft,
    RelationRecord,
    ScheduleDraft,
    ScheduleRecord,
    SourceRecord,
    TaskDraft,
    TaskRecord,
)
from relink.kernel.retrieval import SearchCandidate
from relink.plugins.protocol import PackInstallationRecord

from .models import (
    Analysis,
    Action,
    CognitiveObject,
    Goal,
    PackInstallation,
    Relation,
    Schedule,
    Source,
    Subject,
    Task,
)


def _ensure_subject(connection: Connection, subject_id: str) -> None:
    existing = connection.execute(
        select(Subject.id).where(Subject.id == subject_id)
    ).scalar_one_or_none()
    if existing is None:
        connection.execute(insert(Subject).values(id=subject_id))


def save_capture(connection: Connection, captured: CaptureDraft) -> CaptureDraft:
    """Persist a source and its source-linked cognitive object."""
    _ensure_subject(connection, captured.object.subject_id)
    connection.execute(
        insert(Source).values(
            id=captured.source.id,
            subject_id=captured.object.subject_id,
            source_type=captured.source.source_type,
            external_id=captured.source.external_id,
            uri=captured.source.uri,
            raw_content=captured.source.raw_content,
            metadata_json=captured.source.metadata,
            created_at=captured.source.created_at,
        )
    )
    connection.execute(
        insert(CognitiveObject).values(
            id=captured.object.id,
            subject_id=captured.object.subject_id,
            kind=captured.object.kind,
            namespace=captured.object.namespace,
            content=captured.object.content,
            source_id=captured.object.source_id,
            metadata_json=captured.object.metadata,
            status=captured.object.status,
            created_at=captured.object.created_at,
            updated_at=captured.object.created_at,
        )
    )
    return captured


def save_relation(
    connection: Connection,
    *,
    subject_id: str,
    source_object_id: str,
    target_object_id: str,
    relation_type: str,
    confidence: float | None = None,
    evidence_object_id: str | None = None,
) -> str:
    relation_id = str(uuid4())
    connection.execute(
        insert(Relation).values(
            id=relation_id,
            subject_id=subject_id,
            source_object_id=source_object_id,
            target_object_id=target_object_id,
            relation_type=relation_type,
            confidence=confidence,
            evidence_object_id=evidence_object_id,
        )
    )
    return relation_id


def save_analysis(
    connection: Connection,
    *,
    subject_id: str,
    subject_object_ids: Sequence[str],
    question: str,
    answer: str,
    evidence_object_ids: Sequence[str],
    model_metadata: dict[str, Any] | None = None,
) -> str:
    analysis_id = str(uuid4())
    connection.execute(
        insert(Analysis).values(
            id=analysis_id,
            subject_id=subject_id,
            subject_object_ids=list(subject_object_ids),
            question=question,
            answer=answer,
            evidence_object_ids=list(evidence_object_ids),
            model_metadata=dict(model_metadata or {}),
        )
    )
    return analysis_id


def save_goal(
    connection: Connection,
    *,
    subject_id: str,
    title: str,
    description: str | None,
    metadata: dict[str, Any],
) -> str:
    _ensure_subject(connection, subject_id)
    goal_id = str(uuid4())
    connection.execute(
        insert(Goal).values(
            id=goal_id,
            subject_id=subject_id,
            title=title,
            description=description,
            status="active",
            metadata_json=dict(metadata),
        )
    )
    return goal_id


def update_goal(
    connection: Connection,
    *,
    subject_id: str,
    goal_id: str,
    status: str | None = None,
    title: str | None = None,
) -> bool:
    values: dict[str, Any] = {}
    if status is not None:
        values["status"] = status
    if title is not None:
        values["title"] = title
    if not values:
        return False
    from sqlalchemy import update

    result = connection.execute(
        update(Goal)
        .where(Goal.id == goal_id, Goal.subject_id == subject_id)
        .values(**values)
    )
    return result.rowcount == 1


def save_task(connection: Connection, draft: TaskDraft) -> str:
    task_id = str(uuid4())
    connection.execute(
        insert(Task).values(
            id=task_id,
            subject_id=draft.subject_id,
            goal_id=draft.goal_id,
            title=draft.title,
            description=draft.description,
            status=draft.status,
            due_at=draft.due_at,
            metadata_json=dict(draft.metadata),
            created_at=draft.created_at,
            updated_at=draft.created_at,
        )
    )
    return task_id


def _source_record(source: Source) -> SourceRecord:
    return SourceRecord(
        id=source.id,
        subject_id=source.subject_id,
        source_type=source.source_type,
        external_id=source.external_id,
        uri=source.uri,
        raw_content=source.raw_content,
        metadata=dict(source.metadata_json),
        created_at=source.created_at,
    )


def _object_record(
    object_row: CognitiveObject,
    source: Source,
) -> ObjectRecord:
    return ObjectRecord(
        id=object_row.id,
        subject_id=object_row.subject_id,
        kind=object_row.kind,
        namespace=object_row.namespace,
        content=object_row.content,
        source_id=object_row.source_id,
        metadata=dict(object_row.metadata_json),
        status=object_row.status,
        created_at=object_row.created_at,
        updated_at=object_row.updated_at,
        source=_source_record(source),
        embedding_model=object_row.embedding_model,
    )


def _relation_record(relation: Relation) -> RelationRecord:
    return RelationRecord(
        id=relation.id,
        subject_id=relation.subject_id,
        source_object_id=relation.source_object_id,
        target_object_id=relation.target_object_id,
        relation_type=relation.relation_type,
        confidence=relation.confidence,
        evidence_object_id=relation.evidence_object_id,
        created_at=relation.created_at,
    )


def _goal_record(goal: Goal) -> GoalRecord:
    return GoalRecord(
        id=goal.id,
        subject_id=goal.subject_id,
        title=goal.title,
        description=goal.description,
        status=goal.status,
        metadata=dict(goal.metadata_json),
        created_at=goal.created_at,
        updated_at=goal.updated_at,
    )


def _task_record(task: Task) -> TaskRecord:
    return TaskRecord(
        id=task.id,
        subject_id=task.subject_id,
        goal_id=task.goal_id,
        title=task.title,
        description=task.description,
        status=task.status,
        due_at=task.due_at,
        metadata=dict(task.metadata_json),
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _action_record(action: Action) -> ActionRecord:
    return ActionRecord(
        id=action.id,
        subject_id=action.subject_id,
        action_type=action.action_type,
        payload=dict(action.payload_json),
        status=action.status,
        pack_id=action.pack_id,
        workflow_id=action.workflow_id,
        dedup_key=action.dedup_key,
        scheduled_at=action.scheduled_at,
        executed_at=action.executed_at,
        failure_reason=action.failure_reason,
        created_at=action.created_at,
    )


def _schedule_record(schedule: Schedule) -> ScheduleRecord:
    return ScheduleRecord(
        id=schedule.id,
        subject_id=schedule.subject_id,
        pack_id=schedule.pack_id,
        workflow_id=schedule.workflow_id,
        enabled=schedule.enabled,
        timezone=schedule.timezone,
        schedule_rule=schedule.schedule_rule,
        quiet_hours=dict(schedule.quiet_hours),
        cooldown_seconds=schedule.cooldown_seconds,
        configuration=dict(schedule.configuration),
        next_run_at=schedule.next_run_at,
        created_at=schedule.created_at,
        updated_at=schedule.updated_at,
    )


class SqlAlchemyKernelRepository:
    """SQLAlchemy adapter for the domain-agnostic Cognitive Kernel ports."""

    def __init__(self, bind: Engine | Connection) -> None:
        self.bind = bind

    @contextmanager
    def _connection(self) -> Iterator[Connection]:
        if isinstance(self.bind, Engine):
            with self.bind.begin() as connection:
                yield connection
        else:
            yield self.bind

    @contextmanager
    def _session(self) -> Iterator[Session]:
        with Session(self.bind) as session:
            yield session

    def save_capture(self, captured: CaptureDraft) -> None:
        with self._connection() as connection:
            save_capture(connection, captured)

    def get_source(
        self,
        subject_id: str,
        source_id: str,
    ) -> SourceRecord | None:
        with self._session() as session:
            source = session.scalar(
                select(Source).where(
                    Source.id == source_id,
                    Source.subject_id == subject_id,
                )
            )
            return None if source is None else _source_record(source)

    def get_object(
        self,
        subject_id: str,
        object_id: str,
    ) -> ObjectRecord | None:
        with self._session() as session:
            row = session.execute(
                select(CognitiveObject, Source)
                .join(Source, CognitiveObject.source_id == Source.id)
                .where(
                    CognitiveObject.subject_id == subject_id,
                    CognitiveObject.id == object_id,
                )
            ).one_or_none()
            if row is None:
                return None
            return _object_record(row[0], row[1])

    def save_embedding(
        self,
        *,
        subject_id: str,
        object_id: str,
        model: str,
        embedding: Sequence[float],
    ) -> None:
        try:
            with self._connection() as connection:
                result = connection.execute(
                    update(CognitiveObject)
                    .where(
                        CognitiveObject.id == object_id,
                        CognitiveObject.subject_id == subject_id,
                    )
                    .values(
                        embedding=list(embedding),
                        embedding_model=model,
                    )
                )
        except SQLAlchemyError as exc:
            raise EmbeddingProviderError("embedding storage failed") from exc
        if result.rowcount != 1:
            raise EmbeddingProviderError("embedding object was not found")

    def list_objects(
        self,
        *,
        subject_id: str,
        namespace: str | None,
        kinds: Sequence[str] | None,
        status: str | None,
        limit: int,
    ) -> list[ObjectRecord]:
        with self._session() as session:
            statement = (
                select(CognitiveObject, Source)
                .join(Source, CognitiveObject.source_id == Source.id)
                .where(CognitiveObject.subject_id == subject_id)
            )
            if namespace:
                statement = statement.where(CognitiveObject.namespace == namespace)
            if kinds:
                statement = statement.where(CognitiveObject.kind.in_(tuple(kinds)))
            if status:
                statement = statement.where(CognitiveObject.status == status)
            rows = session.execute(
                statement.order_by(CognitiveObject.created_at.desc()).limit(limit)
            ).all()
        return [
            _object_record(object_row, source)
            for object_row, source in rows
        ]

    def list_objects_requiring_embedding(
        self,
        *,
        model: str,
        after_id: str | None,
        limit: int,
    ) -> list[ObjectRecord]:
        with self._session() as session:
            statement = (
                select(CognitiveObject, Source)
                .join(Source, CognitiveObject.source_id == Source.id)
                .where(
                    or_(
                        CognitiveObject.embedding.is_(None),
                        CognitiveObject.embedding_model.is_distinct_from(model),
                    )
                )
                .order_by(CognitiveObject.id)
                .limit(limit)
            )
            if after_id is not None:
                statement = statement.where(CognitiveObject.id > after_id)
            rows = session.execute(statement).all()
        return [
            _object_record(object_row, source)
            for object_row, source in rows
        ]

    def keyword(
        self,
        *,
        subject_id: str,
        query: str,
        namespace: str | None,
        kind: str | None,
        status: str | None,
        limit: int,
    ) -> list[SearchCandidate]:
        with self._session() as session:
            statement = (
                select(CognitiveObject, Source)
                .join(Source, CognitiveObject.source_id == Source.id)
                .where(CognitiveObject.subject_id == subject_id)
            )
            if namespace:
                statement = statement.where(
                    CognitiveObject.namespace == namespace
                )
            if kind:
                statement = statement.where(CognitiveObject.kind == kind)
            if status:
                statement = statement.where(CognitiveObject.status == status)

            if query.strip():
                ts_query = func.plainto_tsquery("simple", query.strip())
                rank = func.ts_rank(
                    CognitiveObject.search_vector,
                    ts_query,
                ).label("rank")
                statement = (
                    select(CognitiveObject, Source, rank)
                    .select_from(CognitiveObject)
                    .join(Source, CognitiveObject.source_id == Source.id)
                    .where(
                        CognitiveObject.subject_id == subject_id,
                        CognitiveObject.search_vector.op("@@")(ts_query),
                    )
                )
                if namespace:
                    statement = statement.where(
                        CognitiveObject.namespace == namespace
                    )
                if kind:
                    statement = statement.where(CognitiveObject.kind == kind)
                if status:
                    statement = statement.where(CognitiveObject.status == status)
                statement = statement.order_by(rank.desc())
                rows = session.execute(statement.limit(limit)).all()
                return [
                    SearchCandidate(
                        object=_object_record(row[0], row[1]),
                        score=float(row[2] or 0),
                        reason="keyword",
                    )
                    for row in rows
                ]

            rows = session.execute(
                statement.order_by(CognitiveObject.created_at.desc()).limit(limit)
            ).all()
            return [
                SearchCandidate(
                    object=_object_record(object_row, source),
                    score=1.0 - index / max(len(rows), 1),
                    reason="keyword",
                )
                for index, (object_row, source) in enumerate(rows)
            ]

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
    ) -> list[SearchCandidate]:
        distance = CognitiveObject.embedding.cosine_distance(
            list(embedding)
        ).label("distance")
        statement = (
            select(CognitiveObject, Source, distance)
            .join(Source, CognitiveObject.source_id == Source.id)
            .where(
                CognitiveObject.subject_id == subject_id,
                CognitiveObject.embedding.is_not(None),
                CognitiveObject.embedding_model == model,
            )
        )
        if namespace:
            statement = statement.where(CognitiveObject.namespace == namespace)
        if kind:
            statement = statement.where(CognitiveObject.kind == kind)
        if status:
            statement = statement.where(CognitiveObject.status == status)
        try:
            with self._session() as session:
                rows = session.execute(
                    statement.order_by(distance).limit(limit)
                ).all()
        except SQLAlchemyError as exc:
            raise EmbeddingProviderError("semantic storage query failed") from exc
        return [
            SearchCandidate(
                object=_object_record(object_row, source),
                score=1 - float(row_distance),
                reason="semantic",
            )
            for object_row, source, row_distance in rows
        ]

    def create_relation(self, draft: RelationDraft) -> RelationRecord:
        with self._connection() as connection:
            relation_id = save_relation(
                connection,
                subject_id=draft.subject_id,
                source_object_id=draft.source_object_id,
                target_object_id=draft.target_object_id,
                relation_type=draft.relation_type,
                confidence=draft.confidence,
                evidence_object_id=draft.evidence_object_id,
            )
        return RelationRecord(
            id=relation_id,
            subject_id=draft.subject_id,
            source_object_id=draft.source_object_id,
            target_object_id=draft.target_object_id,
            relation_type=draft.relation_type,
            confidence=draft.confidence,
            evidence_object_id=draft.evidence_object_id,
            created_at=draft.created_at,
        )

    def related(
        self,
        subject_id: str,
        object_id: str,
        limit: int,
    ) -> list[tuple[RelationRecord, ObjectRecord]]:
        with self._session() as session:
            relations = list(
                session.scalars(
                    select(Relation)
                    .where(
                        Relation.subject_id == subject_id,
                        (Relation.source_object_id == object_id)
                        | (Relation.target_object_id == object_id),
                    )
                    .order_by(Relation.created_at.desc())
                    .limit(limit)
                )
            )
            related_ids = [
                (
                    relation.target_object_id
                    if relation.source_object_id == object_id
                    else relation.source_object_id
                )
                for relation in relations
            ]
            if not related_ids:
                return []
            rows = session.execute(
                select(CognitiveObject, Source)
                .join(Source, CognitiveObject.source_id == Source.id)
                .where(
                    CognitiveObject.subject_id == subject_id,
                    CognitiveObject.id.in_(related_ids),
                )
            ).all()
            rows_by_id = {
                object_row.id: _object_record(object_row, source)
                for object_row, source in rows
            }
            return [
                (_relation_record(relation), rows_by_id[related_id])
                for relation, related_id in zip(relations, related_ids)
                if related_id in rows_by_id
            ]

    def save_analysis(self, draft: AnalysisDraft) -> AnalysisRecord:
        with self._connection() as connection:
            analysis_id = save_analysis(
                connection,
                subject_id=draft.subject_id,
                subject_object_ids=draft.subject_object_ids,
                question=draft.question,
                answer=draft.answer,
                evidence_object_ids=draft.evidence_object_ids,
                model_metadata=draft.model_metadata,
            )
        return AnalysisRecord(
            id=analysis_id,
            subject_id=draft.subject_id,
            subject_object_ids=draft.subject_object_ids,
            question=draft.question,
            answer=draft.answer,
            evidence_object_ids=draft.evidence_object_ids,
            model_metadata=draft.model_metadata,
            created_at=draft.created_at,
        )

    def save_goal(self, draft: GoalDraft) -> GoalRecord:
        with self._connection() as connection:
            goal_id = save_goal(
                connection,
                subject_id=draft.subject_id,
                title=draft.title,
                description=draft.description,
                metadata=draft.metadata,
            )
        goal = self.get_goal(draft.subject_id, goal_id)
        if goal is None:
            raise RuntimeError("saved goal could not be loaded")
        return goal

    def update_goal(
        self,
        *,
        subject_id: str,
        goal_id: str,
        status: str | None,
        title: str | None,
    ) -> GoalRecord | None:
        with self._connection() as connection:
            if not update_goal(
                connection,
                subject_id=subject_id,
                goal_id=goal_id,
                status=status,
                title=title,
            ):
                return None
        return self.get_goal(subject_id, goal_id)

    def get_goal(self, subject_id: str, goal_id: str) -> GoalRecord | None:
        with self._session() as session:
            goal = session.scalar(
                select(Goal).where(
                    Goal.id == goal_id,
                    Goal.subject_id == subject_id,
                )
            )
            return None if goal is None else _goal_record(goal)

    def save_task(self, draft: TaskDraft) -> TaskRecord:
        with self._connection() as connection:
            task_id = save_task(connection, draft)
        task = self.get_task(draft.subject_id, task_id)
        if task is None:
            raise RuntimeError("saved task could not be loaded")
        return task

    def get_task(self, subject_id: str, task_id: str) -> TaskRecord | None:
        with self._session() as session:
            task = session.scalar(
                select(Task).where(
                    Task.id == task_id,
                    Task.subject_id == subject_id,
                )
            )
            return None if task is None else _task_record(task)

    def list_tasks(
        self,
        *,
        subject_id: str,
        goal_id: str | None,
        status: str | None,
        limit: int,
    ) -> list[TaskRecord]:
        with self._session() as session:
            statement = select(Task).where(Task.subject_id == subject_id)
            if goal_id is not None:
                statement = statement.where(Task.goal_id == goal_id)
            if status is not None:
                statement = statement.where(Task.status == status)
            tasks = session.scalars(
                statement.order_by(Task.created_at.desc()).limit(limit)
            ).all()
        return [_task_record(task) for task in tasks]

    def update_task(
        self,
        *,
        subject_id: str,
        task_id: str,
        status: str | None,
        title: str | None,
        description: str | None,
        due_at,
    ) -> TaskRecord | None:
        values: dict[str, Any] = {}
        if status is not None:
            values["status"] = status
        if title is not None:
            values["title"] = title
        if description is not None:
            values["description"] = description
        if due_at is not None:
            values["due_at"] = due_at
        if not values:
            return None
        with self._connection() as connection:
            result = connection.execute(
                update(Task)
                .where(Task.id == task_id, Task.subject_id == subject_id)
                .values(**values)
            )
            if result.rowcount != 1:
                return None
        return self.get_task(subject_id, task_id)

    def find_by_dedup_key(
        self,
        subject_id: str,
        dedup_key: str,
    ) -> ActionRecord | None:
        with self._session() as session:
            action = session.scalar(
                select(Action).where(
                    Action.subject_id == subject_id,
                    Action.dedup_key == dedup_key,
                )
            )
            return None if action is None else _action_record(action)

    def latest_for_dedup_key(
        self,
        subject_id: str,
        dedup_key: str,
    ) -> ActionRecord | None:
        with self._session() as session:
            action = session.scalar(
                select(Action)
                .where(
                    Action.subject_id == subject_id,
                    Action.dedup_key == dedup_key,
                )
                .order_by(Action.created_at.desc())
            )
            return None if action is None else _action_record(action)

    def save_action(self, draft: ActionDraft) -> ActionRecord:
        existing = self.find_by_dedup_key(draft.subject_id, draft.dedup_key)
        if existing is not None:
            return existing
        action_id = str(uuid4())
        with self._connection() as connection:
            _ensure_subject(connection, draft.subject_id)
            connection.execute(
                postgres_insert(Action)
                .values(
                    id=action_id,
                    subject_id=draft.subject_id,
                    action_type=draft.action_type,
                    pack_id=draft.pack_id,
                    workflow_id=draft.workflow_id,
                    dedup_key=draft.dedup_key,
                    payload_json=dict(draft.payload),
                    status=draft.status,
                    scheduled_at=draft.scheduled_at,
                    executed_at=draft.executed_at,
                    failure_reason=draft.failure_reason,
                    created_at=draft.created_at,
                )
                .on_conflict_do_nothing(
                    index_elements=["subject_id", "dedup_key"]
                )
            )
        action = self.get_action(draft.subject_id, action_id)
        if action is None:
            raise RuntimeError("saved action could not be loaded")
        return action

    def get_action(self, subject_id: str, action_id: str) -> ActionRecord | None:
        with self._session() as session:
            action = session.scalar(
                select(Action).where(
                    Action.id == action_id,
                    Action.subject_id == subject_id,
                )
            )
            return None if action is None else _action_record(action)

    def update_action(
        self,
        *,
        subject_id: str,
        action_id: str,
        status: str,
        executed_at: datetime | None,
        failure_reason: str | None,
    ) -> ActionRecord | None:
        with self._connection() as connection:
            result = connection.execute(
                update(Action)
                .where(
                    Action.id == action_id,
                    Action.subject_id == subject_id,
                )
                .values(
                    status=status,
                    executed_at=executed_at,
                    failure_reason=failure_reason,
                )
            )
            if result.rowcount != 1:
                return None
        return self.get_action(subject_id, action_id)

    def save_schedule(self, draft: ScheduleDraft) -> ScheduleRecord:
        schedule_id = str(uuid4())
        with self._connection() as connection:
            _ensure_subject(connection, draft.subject_id)
            connection.execute(
                insert(Schedule).values(
                    id=schedule_id,
                    subject_id=draft.subject_id,
                    pack_id=draft.pack_id,
                    workflow_id=draft.workflow_id,
                    enabled=draft.enabled,
                    timezone=draft.timezone,
                    schedule_rule=draft.schedule_rule,
                    quiet_hours=dict(draft.quiet_hours),
                    cooldown_seconds=draft.cooldown_seconds,
                    configuration=dict(draft.configuration),
                    next_run_at=draft.next_run_at,
                    created_at=draft.created_at,
                    updated_at=draft.created_at,
                )
            )
        schedule = self.get_schedule(draft.subject_id, schedule_id)
        if schedule is None:
            raise RuntimeError("saved schedule could not be loaded")
        return schedule

    def get_schedule(
        self,
        subject_id: str,
        schedule_id: str,
    ) -> ScheduleRecord | None:
        with self._session() as session:
            schedule = session.scalar(
                select(Schedule).where(
                    Schedule.id == schedule_id,
                    Schedule.subject_id == subject_id,
                )
            )
            return None if schedule is None else _schedule_record(schedule)

    def list_due_schedules(self, now: datetime) -> list[ScheduleRecord]:
        with self._session() as session:
            schedules = session.scalars(
                select(Schedule)
                .where(
                    Schedule.enabled.is_(True),
                    Schedule.next_run_at.is_not(None),
                    Schedule.next_run_at <= now,
                )
                .order_by(Schedule.next_run_at.asc())
            ).all()
        return [_schedule_record(schedule) for schedule in schedules]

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
        values: dict[str, Any] = {}
        if enabled is not None:
            values["enabled"] = enabled
        if timezone is not None:
            values["timezone"] = timezone
        if schedule_rule is not None:
            values["schedule_rule"] = schedule_rule
        if quiet_hours is not None:
            values["quiet_hours"] = dict(quiet_hours)
        if cooldown_seconds is not None:
            values["cooldown_seconds"] = cooldown_seconds
        if configuration is not None:
            values["configuration"] = dict(configuration)
        if next_run_at is not None:
            values["next_run_at"] = next_run_at
        if not values:
            return None
        with self._connection() as connection:
            result = connection.execute(
                update(Schedule)
                .where(
                    Schedule.id == schedule_id,
                    Schedule.subject_id == subject_id,
                )
                .values(**values)
            )
            if result.rowcount != 1:
                return None
        return self.get_schedule(subject_id, schedule_id)


class SqlAlchemyPackInstallationRepository:
    def __init__(self, bind: Engine | Connection) -> None:
        self.bind = bind

    @contextmanager
    def _connection(self) -> Iterator[Connection]:
        if isinstance(self.bind, Engine):
            with self.bind.begin() as connection:
                yield connection
        else:
            yield self.bind

    def save_installation(self, record: PackInstallationRecord) -> None:
        values = {
            "pack_id": record.pack_id,
            "package_name": record.package_name,
            "package_version": record.package_version,
            "source": record.source,
            "source_revision": record.source_revision,
            "enabled": record.enabled,
            "configuration_json": dict(record.configuration),
        }
        with self._connection() as connection:
            existing = connection.execute(
                select(PackInstallation.pack_id).where(
                    PackInstallation.pack_id == record.pack_id
                )
            ).scalar_one_or_none()
            if existing is None:
                connection.execute(insert(PackInstallation).values(**values))
            else:
                connection.execute(
                    update(PackInstallation)
                    .where(PackInstallation.pack_id == record.pack_id)
                    .values(**values)
                )

    def list_enabled_pack_ids(self) -> set[str]:
        return {
            record.pack_id
            for record in self.list_enabled_installations()
        }

    def list_installations(self) -> list[PackInstallationRecord]:
        if not inspect(self.bind).has_table("pack_installations"):
            return []
        with self._connection() as connection:
            rows = connection.execute(
                select(
                    PackInstallation.pack_id,
                    PackInstallation.package_name,
                    PackInstallation.package_version,
                    PackInstallation.source,
                    PackInstallation.source_revision,
                    PackInstallation.enabled,
                    PackInstallation.configuration_json,
                )
            ).all()
        return [
            PackInstallationRecord(
                pack_id=row.pack_id,
                package_name=row.package_name,
                package_version=row.package_version,
                source=row.source,
                source_revision=row.source_revision,
                enabled=row.enabled,
                configuration=dict(row.configuration_json),
            )
            for row in rows
        ]

    def list_enabled_installations(self) -> list[PackInstallationRecord]:
        return [record for record in self.list_installations() if record.enabled]
