from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NutritionEstimate:
    totals: dict[str, float]
    targets: dict[str, float]
    assumptions: list[str]
    metadata: dict[str, Any]
