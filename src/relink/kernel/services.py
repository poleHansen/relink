from __future__ import annotations

from typing import Any
from uuid import uuid4

from .analysis import build_analysis, persist_analysis
from .models import (
    AnalysisRecord,
    CaptureDraft,
    ObjectRecord,
    RelationRecord,
)
from .objects import persist_capture
from .ports import (
    AnalysisRepository,
    Clock,
    EmbeddingProvider,
    ObjectRepository,
    RelationRepository,
    SearchProvider,
)
from .relations import build_relation, persist_relation, related_objects
from .retrieval import RetrievalResult, hybrid_search, merge_candidates, SearchCandidate
from .models import ObjectDraft, SourceDraft, utc_now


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
        embeddings: EmbeddingProvider | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.objects = objects
        self.search_provider = search
        self.relation_repository = relations
        self.analysis_repository = analyses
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
        return persist_capture(self.objects, captured)

    def get(self, *, subject_id: str, object_id: str) -> ObjectRecord | None:
        if self.objects is None:
            raise RuntimeError("object repository is not configured")
        return self.objects.get_object(subject_id, object_id)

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
        results = hybrid_search(
            self.search_provider,
            self.embedding_provider,
            subject_id=subject_id,
            query=query,
            namespace=namespace,
            kind=kind,
            status=status,
            limit=bounded_limit,
        )
        if not include_related or self.relation_repository is None:
            return results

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
            related_candidates,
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
