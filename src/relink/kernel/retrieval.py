from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .models import ObjectRecord, SearchCandidate
from .ports import SearchProvider


@dataclass(frozen=True)
class RetrievalResult:
    object: ObjectRecord
    score: float
    reason: str


def merge_candidates(
    primary: Sequence[SearchCandidate],
    related: Sequence[SearchCandidate] = (),
    *,
    limit: int,
) -> list[RetrievalResult]:
    merged: dict[str, tuple[ObjectRecord, float, set[str]]] = {}
    for candidate, weight in [
        *((item, 1.0) for item in primary),
        *((item, 0.4) for item in related),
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


def keyword_search(
    provider: SearchProvider,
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
    return merge_candidates(keyword, limit=limit)
