from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from relink.kernel.services import CognitiveKernel


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def now(self) -> datetime:
        return self.current


class MemoryActionRepository:
    def __init__(self) -> None:
        self.actions: list[SimpleNamespace] = []

    def find_by_dedup_key(self, subject_id: str, dedup_key: str):
        return next(
            (
                action
                for action in self.actions
                if action.subject_id == subject_id
                and action.dedup_key == dedup_key
            ),
            None,
        )

    def save_action(self, draft):
        action = SimpleNamespace(
            id=f"action-{len(self.actions) + 1}",
            subject_id=draft.subject_id,
            action_type=draft.action_type,
            payload=draft.payload,
            status=draft.status,
            pack_id=draft.pack_id,
            workflow_id=draft.workflow_id,
            dedup_key=draft.dedup_key,
            scheduled_at=draft.scheduled_at,
            executed_at=draft.executed_at,
            failure_reason=draft.failure_reason,
            created_at=draft.created_at,
        )
        self.actions.append(action)
        return action

    def update_action(self, **kwargs):
        action = next(
            (
                item
                for item in self.actions
                if item.id == kwargs["action_id"]
                and item.subject_id == kwargs["subject_id"]
            ),
            None,
        )
        if action is None:
            return None
        for field in ("status", "executed_at", "failure_reason"):
            value = kwargs.get(field)
            if value is not None:
                setattr(action, field, value)
        return action

    def latest_for_dedup_key(self, subject_id: str, dedup_key: str):
        return self.find_by_dedup_key(subject_id, dedup_key)


def test_create_action_is_idempotent_for_subject_and_dedup_key():
    repository = MemoryActionRepository()
    kernel = CognitiveKernel(
        objects=None,
        actions=repository,
        clock=FixedClock(datetime(2026, 8, 30, 1, tzinfo=timezone.utc)),
    )

    first = kernel.create_action(
        subject_id="subject-1",
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "补充蛋白质"},
    )
    second = kernel.create_action(
        subject_id="subject-1",
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "不同内容不应覆盖原 Action"},
    )

    assert second.id == first.id
    assert len(repository.actions) == 1
    assert second.payload == {"message": "补充蛋白质"}

    other_subject = kernel.create_action(
        subject_id="subject-2",
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "另一个用户可以创建同名 Action"},
    )
    assert other_subject.id != first.id
    assert len(repository.actions) == 2


def test_update_action_records_delivery_and_failure_states():
    now = datetime(2026, 8, 30, 1, tzinfo=timezone.utc)
    repository = MemoryActionRepository()
    kernel = CognitiveKernel(
        objects=None,
        actions=repository,
        clock=FixedClock(now),
    )
    action = kernel.create_action(
        subject_id="subject-1",
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "补充蛋白质"},
    )

    delivered = kernel.update_action(
        subject_id="subject-1",
        action_id=action.id,
        status="delivered",
    )

    assert delivered.status == "delivered"
    assert delivered.executed_at == now

    failed = kernel.update_action(
        subject_id="subject-1",
        action_id=action.id,
        status="failed",
        failure_reason="channel unavailable",
    )

    assert failed.status == "failed"
    assert failed.failure_reason == "channel unavailable"


def test_action_policy_suppresses_quiet_hours_and_cooldown():
    now = datetime(2026, 8, 30, 15, 30, tzinfo=timezone.utc)
    repository = MemoryActionRepository()
    existing = SimpleNamespace(
        subject_id="subject-1",
        dedup_key="health:2026-08-30",
        created_at=now - timedelta(minutes=30),
    )
    repository.actions.append(existing)
    kernel = CognitiveKernel(
        objects=None,
        actions=repository,
        clock=FixedClock(now),
    )

    assert kernel.action_suppression_reason(
        subject_id="subject-1",
        dedup_key="new-action",
        timezone_name="Asia/Shanghai",
        quiet_hours={"start": "22:00", "end": "08:00"},
        now=datetime(2026, 8, 30, 14, 30, tzinfo=timezone.utc),
    ) == "quiet_hours"
    assert kernel.action_suppression_reason(
        subject_id="subject-1",
        dedup_key="health:2026-08-30",
        timezone_name="Asia/Shanghai",
        quiet_hours={},
        cooldown_seconds=3600,
    ) == "cooldown"
