from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Sequence
from uuid import uuid4

from sqlalchemy import Float, func, insert, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from relink.kernel.models import CaptureDraft
from relink.kernel.models import (
    AnalysisDraft,
    AnalysisRecord,
    ObjectRecord,
    RelationDraft,
    RelationRecord,
    SourceRecord,
)
from relink.kernel.retrieval import SearchCandidate

from .models import Analysis, CognitiveObject, Goal, Relation, Source, Subject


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
    profile: dict[str, Any],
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
            metadata_json={"profile": dict(profile)},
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
        namespace: str | None,
        kind: str | None,
        status: str | None,
        limit: int,
    ) -> list[SearchCandidate]:
        distance = CognitiveObject.embedding.cosine_distance(list(embedding))
        statement = (
            select(CognitiveObject, Source, distance.label("distance"))
            .join(Source, CognitiveObject.source_id == Source.id)
            .where(
                CognitiveObject.subject_id == subject_id,
                CognitiveObject.embedding.is_not(None),
            )
            .order_by(distance.asc())
        )
        if namespace:
            statement = statement.where(CognitiveObject.namespace == namespace)
        if kind:
            statement = statement.where(CognitiveObject.kind == kind)
        if status:
            statement = statement.where(CognitiveObject.status == status)

        with self._session() as session:
            rows = session.execute(statement.limit(limit)).all()
        return [
            SearchCandidate(
                object=_object_record(row[0], row[1]),
                score=max(0.0, 1.0 - float(row[2])),
                reason="semantic",
            )
            for row in rows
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
