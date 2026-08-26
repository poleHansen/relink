from __future__ import annotations

from .models import CaptureDraft
from .ports import ObjectRepository


def persist_capture(
    repository: ObjectRepository,
    captured: CaptureDraft,
) -> CaptureDraft:
    if captured.object.source_id != captured.source.id:
        raise ValueError("object source_id must reference the captured source")
    repository.save_capture(captured)
    return captured
