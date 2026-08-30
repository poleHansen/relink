from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import delete, inspect, select

from relink.plugins.protocol import PackInstallationRecord
from relink.settings import Settings
from relink.storage.db import create_engine
from relink.storage.models import PackInstallation
import relink.storage.repositories as repositories
from relink.storage.repositories import SqlAlchemyPackInstallationRepository


@pytest.fixture
def pack_ids():
    suffix = uuid4().hex
    return {
        "health": f"test.health.{suffix}",
        "ideas": f"test.ideas.{suffix}",
    }


@pytest.fixture
def pack_repository(engine, pack_ids):
    if not inspect(engine).has_table("pack_installations"):
        pytest.skip("pack_installations table is missing; run alembic upgrade head")
    test_pack_ids = tuple(pack_ids.values())
    with engine.begin() as connection:
        connection.execute(
            delete(PackInstallation).where(
                PackInstallation.pack_id.in_(test_pack_ids)
            )
        )
    yield SqlAlchemyPackInstallationRepository(engine)
    with engine.begin() as connection:
        connection.execute(
            delete(PackInstallation).where(
                PackInstallation.pack_id.in_(test_pack_ids)
            )
        )


@pytest.fixture
def engine():
    try:
        settings = Settings()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"DATABASE_URL is required for pack installation tests: {exc}")
    engine = create_engine(settings.database_url)
    try:
        yield engine
    finally:
        engine.dispose()


def test_pack_installation_repository_persists_enablement(
    pack_repository,
    engine,
    pack_ids,
):
    record = PackInstallationRecord(
        pack_id=pack_ids["health"],
        package_name="relink-pack-health",
        package_version="0.1.0",
        source="git+https://example.test/relink-plugins.git#subdirectory=packs/health",
        source_revision="abc123",
        enabled=True,
        configuration={"timezone": "Asia/Shanghai"},
    )

    pack_repository.save_installation(record)

    assert pack_ids["health"] in pack_repository.list_enabled_pack_ids()
    with engine.connect() as connection:
        row = connection.execute(
            select(
                PackInstallation.pack_id,
                PackInstallation.configuration_json,
            ).where(PackInstallation.pack_id == pack_ids["health"])
        ).one()
    assert row.pack_id == pack_ids["health"]
    assert row.configuration_json == {"timezone": "Asia/Shanghai"}


def test_pack_installation_repository_excludes_disabled_packs(
    pack_repository,
    pack_ids,
):
    pack_repository.save_installation(
        PackInstallationRecord(
            pack_id=pack_ids["ideas"],
            package_name="relink-pack-ideas",
            package_version="0.1.0",
            source="local",
            source_revision=None,
            enabled=False,
            configuration={},
        )
    )

    assert pack_ids["ideas"] not in pack_repository.list_enabled_pack_ids()


def test_pack_installation_repository_treats_missing_table_as_no_enabled_packs(
    monkeypatch,
):
    class MissingTableInspector:
        def has_table(self, table_name: str) -> bool:
            assert table_name == "pack_installations"
            return False

    class UnusedBind:
        pass

    monkeypatch.setattr(
        repositories,
        "inspect",
        lambda bind: MissingTableInspector(),
    )

    repository = SqlAlchemyPackInstallationRepository(UnusedBind())

    assert repository.list_enabled_installations() == []
    assert repository.list_enabled_pack_ids() == set()
