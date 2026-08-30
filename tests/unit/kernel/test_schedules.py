from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from relink.kernel.services import CognitiveKernel


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def now(self) -> datetime:
        return self.current


class MemoryScheduleRepository:
    def __init__(self) -> None:
        self.schedules: list[SimpleNamespace] = []

    def save_schedule(self, draft):
        schedule = SimpleNamespace(
            id=f"schedule-{len(self.schedules) + 1}",
            subject_id=draft.subject_id,
            pack_id=draft.pack_id,
            workflow_id=draft.workflow_id,
            enabled=draft.enabled,
            timezone=draft.timezone,
            schedule_rule=draft.schedule_rule,
            quiet_hours=draft.quiet_hours,
            cooldown_seconds=draft.cooldown_seconds,
            configuration=draft.configuration,
            next_run_at=draft.next_run_at,
        )
        self.schedules.append(schedule)
        return schedule

    def list_due_schedules(self, now):
        return [
            schedule
            for schedule in self.schedules
            if schedule.enabled
            and schedule.next_run_at is not None
            and schedule.next_run_at <= now
        ]

    def update_schedule(self, **kwargs):
        schedule = next(
            item
            for item in self.schedules
            if item.id == kwargs["schedule_id"]
            and item.subject_id == kwargs["subject_id"]
        )
        for field in (
            "enabled",
            "timezone",
            "schedule_rule",
            "quiet_hours",
            "cooldown_seconds",
            "configuration",
            "next_run_at",
        ):
            value = kwargs.get(field)
            if value is not None:
                setattr(schedule, field, value)
        return schedule


def test_schedule_creation_normalizes_configuration_and_due_lookup():
    repository = MemoryScheduleRepository()
    now = datetime(2026, 8, 30, 1, tzinfo=timezone.utc)
    kernel = CognitiveKernel(
        objects=None,
        schedules=repository,
        clock=FixedClock(now),
    )

    schedule = kernel.create_schedule(
        subject_id="subject-1",
        pack_id="health",
        workflow_id="daily_review",
        timezone_name="Asia/Shanghai",
        schedule_rule="0 9 * * *",
        quiet_hours={"start": "22:00", "end": "08:00"},
        cooldown_seconds=86400,
        configuration={"channel": "default"},
        next_run_at=now,
    )

    assert schedule.timezone == "Asia/Shanghai"
    assert schedule.cooldown_seconds == 86400
    assert kernel.list_due_schedules(now=now) == [schedule]


def test_schedule_update_can_disable_future_delivery():
    repository = MemoryScheduleRepository()
    now = datetime(2026, 8, 30, 1, tzinfo=timezone.utc)
    kernel = CognitiveKernel(
        objects=None,
        schedules=repository,
        clock=FixedClock(now),
    )
    schedule = kernel.create_schedule(
        subject_id="subject-1",
        pack_id="health",
        workflow_id="daily_review",
        timezone_name="Asia/Shanghai",
        schedule_rule="0 9 * * *",
        next_run_at=now,
    )

    updated = kernel.update_schedule(
        subject_id="subject-1",
        schedule_id=schedule.id,
        enabled=False,
    )

    assert updated.enabled is False
    assert kernel.list_due_schedules(now=now) == []
