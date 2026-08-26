from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class EvidenceDraft:
    content: str
    source_type: str = "web"
    external_id: str | None = None
    uri: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    confidence: float | None = None
