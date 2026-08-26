from __future__ import annotations

import re
from typing import Any, Sequence

from relink.kernel.models import CaptureDraft
from relink.kernel.services import build_capture


def _default_summary(content: str) -> str:
    normalized = content.strip()
    first_sentence = re.split(r"(?<=[。！？.!?])\s*|\n+", normalized, maxsplit=1)[0]
    return first_sentence.rstrip("。！？.!?")[:160]


def build_idea_capture(
    *,
    subject_id: str,
    content: str,
    summary: str | None = None,
    tags: Sequence[str] | None = None,
    uncertainty: str | None = None,
    external_id: str | None = None,
    uri: str | None = None,
    source_type: str = "message",
) -> CaptureDraft:
    cleaned_tags = [tag.strip() for tag in (tags or []) if tag.strip()]
    metadata: dict[str, Any] = {
        "summary": (summary or "").strip() or _default_summary(content),
        "tags": cleaned_tags,
        "uncertainty": (uncertainty or "").strip() or "not_assessed",
    }
    return build_capture(
        subject_id=subject_id,
        content=content,
        kind="idea",
        namespace="ideas",
        source_type=source_type,
        external_id=external_id,
        uri=uri,
        metadata=metadata,
    )
