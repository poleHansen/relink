from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete, inspect

from relink.runtime import create_cognitive_kernel
from relink.settings import Settings
from relink.storage.db import create_engine
from relink.storage.models import Subject


@pytest.fixture
def kernel_and_subject():
    try:
        settings = Settings()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"DATABASE_URL is required for schedule tests: {exc}")
    engine = create_engine(settings.database_url)
    if not inspect(engine).has_table("schedules"):
        pytest.skip("schedules table is missing; run alembic upgrade head")
    subject_id = f"schedule-test-{uuid4().hex}"
    kernel = create_cognitive_kernel(
        engine=engine,
        embedding_config=None,
    )
    yield kernel, engine, subject_id
    with engine.begin() as connection:
        connection.execute(delete(Subject).where(Subject.id == subject_id))
    engine.dispose()


def test_postgres_schedule_filters_disabled_and_future_records(
    kernel_and_subject,
):
    kernel, _, subject_id = kernel_and_subject
    now = datetime(2026, 8, 30, 1, tzinfo=timezone.utc)

    due = kernel.create_schedule(
        subject_id=subject_id,
        pack_id="health",
        workflow_id="daily_review",
        timezone_name="Asia/Shanghai",
        schedule_rule="0 9 * * *",
        quiet_hours={"start": "22:00", "end": "08:00"},
        cooldown_seconds=86400,
        next_run_at=now,
    )
    kernel.create_schedule(
        subject_id=subject_id,
        pack_id="health",
        workflow_id="future_review",
        timezone_name="Asia/Shanghai",
        schedule_rule="0 18 * * *",
        next_run_at=now + timedelta(hours=1),
    )
    disabled = kernel.create_schedule(
        subject_id=subject_id,
        pack_id="ideas",
        workflow_id="daily_review",
        timezone_name="Asia/Shanghai",
        schedule_rule="0 9 * * *",
        enabled=False,
        next_run_at=now,
    )

    assert [item.id for item in kernel.list_due_schedules(now=now)] == [due.id]

    updated = kernel.update_schedule(
        subject_id=subject_id,
        schedule_id=due.id,
        enabled=False,
        configuration={"channel": "default"},
    )

    assert updated.enabled is False
    assert kernel.list_due_schedules(now=now) == []
    assert disabled.enabled is False
