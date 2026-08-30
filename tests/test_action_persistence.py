from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import delete, inspect, select

from relink.runtime import create_cognitive_kernel
from relink.settings import Settings
from relink.storage.db import create_engine
from relink.storage.models import Action, Subject


@pytest.fixture
def kernel_and_subject():
    try:
        settings = Settings()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"DATABASE_URL is required for action tests: {exc}")
    engine = create_engine(settings.database_url)
    if not inspect(engine).has_table("actions"):
        pytest.skip("actions table is missing; run alembic upgrade head")
    subject_id = f"action-test-{uuid4().hex}"
    kernel = create_cognitive_kernel(
        engine=engine,
        embedding_config=None,
    )
    yield kernel, engine, subject_id
    with engine.begin() as connection:
        connection.execute(delete(Subject).where(Subject.id == subject_id))
    engine.dispose()


def test_postgres_action_creation_is_idempotent_and_updates_state(
    kernel_and_subject,
):
    kernel, engine, subject_id = kernel_and_subject

    first = kernel.create_action(
        subject_id=subject_id,
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "补充蛋白质"},
    )
    second = kernel.create_action(
        subject_id=subject_id,
        action_type="reminder",
        pack_id="health",
        workflow_id="daily_review",
        dedup_key="health:2026-08-30",
        payload={"message": "不应覆盖"},
    )

    assert second.id == first.id
    with engine.connect() as connection:
        assert connection.scalar(
            select(Action.id).where(Action.subject_id == subject_id)
        ) == first.id

    delivered = kernel.update_action(
        subject_id=subject_id,
        action_id=first.id,
        status="delivered",
    )
    assert delivered.status == "delivered"
    assert delivered.executed_at is not None

    failed = kernel.update_action(
        subject_id=subject_id,
        action_id=first.id,
        status="failed",
        failure_reason="channel unavailable",
    )
    assert failed.status == "failed"
    assert failed.failure_reason == "channel unavailable"
