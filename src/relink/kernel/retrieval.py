from __future__ import annotations

from typing import Sequence

from .models import ObjectRecord, SearchCandidate
from .ports import EmbeddingProvider, SearchProvider


from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievalResult:
    object: ObjectRecord
    score: float
    reason: str


def merge_candidates(
    keyword: Sequence[SearchCandidate],
    semantic: Sequence[SearchCandidate],
    *,
    limit: int,
) -> list[RetrievalResult]:
    merged: dict[str, tuple[ObjectRecord, float, set[str]]] = {}
    for candidate, weight in [
        *((item, 0.6) for item in keyword),
        *((item, 0.4) for item in semantic),
    ]:
        previous = merged.get(candidate.object.id)
        score = candidate.score * weight
        if previous is None:
            merged[candidate.object.id] = (
                candidate.object,
                score,
                {candidate.reason},
            )
        else:
            object_row, old_score, reasons = previous
            merged[candidate.object.id] = (
                object_row,
                old_score + score,
                reasons | {candidate.reason},
            )

    results = [
        RetrievalResult(
            object=object_row,
            score=score,
            reason="+".join(
                reason for reason in ("keyword", "semantic", "related")
                if reason in reasons
            ),
        )
        for object_row, score, reasons in merged.values()
    ]
    results.sort(key=lambda result: (-result.score, result.object.created_at))
    return results[:limit]


def hybrid_search(
    provider: SearchProvider,
    embedding_provider: EmbeddingProvider | None,
    *,
    subject_id: str,
    query: str,
    namespace: str | None,
    kind: str | None,
    status: str | None,
    limit: int,
) -> list[RetrievalResult]:
    keyword = provider.keyword(
        subject_id=subject_id,
        query=query,
        namespace=namespace,
        kind=kind,
        status=status,
        limit=limit,
    )
    semantic: Sequence[SearchCandidate] = ()
    if embedding_provider is not None and query.strip():
        semantic = provider.semantic(
            subject_id=subject_id,
            embedding=embedding_provider.embed(query),
            namespace=namespace,
            kind=kind,
            status=status,
            limit=limit,
        )
    return merge_candidates(keyword, semantic, limit=limit)
