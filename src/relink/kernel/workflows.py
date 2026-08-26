from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from .models import AnalysisRecord, CaptureDraft, RelationRecord
from .services import CognitiveKernel


@dataclass(frozen=True)
class CaptureWorkflowResult:
    captured: CaptureDraft
    relations: tuple[RelationRecord, ...]


class KernelWorkflow:
    def __init__(self, kernel: CognitiveKernel) -> None:
        self.kernel = kernel

    def capture_and_relate(
        self,
        *,
        subject_id: str,
        content: str,
        kind: str,
        namespace: str,
        source_type: str,
        related_object_ids: Sequence[str] = (),
        metadata: dict[str, Any] | None = None,
    ) -> CaptureWorkflowResult:
        captured = self.kernel.capture(
            subject_id=subject_id,
            content=content,
            kind=kind,
            namespace=namespace,
            source_type=source_type,
            metadata=metadata,
        )
        relations = tuple(
            self.kernel.relate(
                subject_id=subject_id,
                source_object_id=captured.object.id,
                target_object_id=object_id,
                relation_type="related_to",
                confidence=0.5,
            )
            for object_id in related_object_ids
        )
        return CaptureWorkflowResult(captured=captured, relations=relations)

    def analyze(
        self,
        *,
        subject_id: str,
        subject_object_ids: Sequence[str],
        question: str,
        answer: str,
        evidence_object_ids: Sequence[str],
        model_metadata: dict[str, Any] | None = None,
    ) -> AnalysisRecord:
        return self.kernel.analyze(
            subject_id=subject_id,
            subject_object_ids=subject_object_ids,
            question=question,
            answer=answer,
            evidence_object_ids=evidence_object_ids,
            model_metadata=model_metadata,
        )
