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
