from __future__ import annotations

from typing import Any
from uuid import uuid4

from .models import CaptureDraft, ObjectDraft, SourceDraft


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
