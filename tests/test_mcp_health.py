import asyncio

import relink.mcp_server as mcp_server
from relink.integrations.openai_embeddings import OpenAICompatibleEmbeddingProvider
from relink.mcp_server import health_status, server
from relink.settings import EmbeddingConfig
from relink.kernel.models import TaskRecord
from datetime import datetime, timezone


def test_health_status_reports_relink_service():
    assert health_status() == {
        "status": "ok",
        "service": "relink-cognitive",
    }


def test_mcp_server_exposes_health_check_tool():
    tools = asyncio.run(server.list_tools())

    assert [tool.name for tool in tools] == [
        "service_health_check",
        "current_time",
        "pack_list",
        "pack_install",
        "cognitive_capture",
        "cognitive_search",
        "cognitive_related",
        "cognitive_get",
        "task_create",
        "task_list",
        "task_update",
    ]


def test_pack_tools_are_explicitly_distinguished_from_hermes_skills():
    tools = asyncio.run(server.list_tools())
    descriptions = {
        tool.name: tool.description
        for tool in tools
        if tool.name in {"pack_list", "pack_install"}
    }

    assert "official Relink Pack catalog" in descriptions["pack_list"]
    assert "not Hermes skills" in descriptions["pack_list"]
    assert "official Relink Pack catalog" in descriptions["pack_install"]
    assert "not Hermes skills" in descriptions["pack_install"]
    assert "do not call Hermes skill catalog tools" in server.instructions


def test_task_tools_expose_allowed_statuses():
    tools = asyncio.run(server.list_tools())
    create_tool = next(tool for tool in tools if tool.name == "task_create")
    update_tool = next(tool for tool in tools if tool.name == "task_update")

    allowed_statuses = [
        "pending",
        "in_progress",
        "completed",
        "cancelled",
    ]
    assert create_tool.input_schema["properties"]["status"]["enum"] == [
        *allowed_statuses,
    ]
    assert update_tool.input_schema["properties"]["status"]["anyOf"][0]["enum"] == allowed_statuses


def test_task_create_delegates_to_kernel(monkeypatch):
    class FakeKernel:
        def __init__(self):
            self.kwargs = None

        def create_task(self, **kwargs):
            self.kwargs = kwargs
            now = datetime.now(timezone.utc)
            return TaskRecord(
                id="task-1",
                subject_id=kwargs["subject_id"],
                goal_id=kwargs["goal_id"],
                title=kwargs["title"].strip(),
                description=kwargs["description"],
                status=kwargs["status"],
                due_at=kwargs["due_at"],
                metadata=kwargs["metadata"],
                created_at=now,
                updated_at=now,
            )

    kernel = FakeKernel()
    monkeypatch.setattr(mcp_server, "_cognitive_kernel", lambda: kernel)

    result = mcp_server.task_create(
        subject_id="default",
        goal_id="goal-1",
        title="记录晚餐",
        description="补充蛋白质",
        status="pending",
    )

    assert kernel.kwargs == {
        "subject_id": "default",
        "title": "记录晚餐",
        "goal_id": "goal-1",
        "description": "补充蛋白质",
        "status": "pending",
        "due_at": None,
        "metadata": None,
    }
    assert result["status"] == "ok"
    assert result["object_ids"] == ["task-1"]
    assert result["sources"] == []
    assert "记录晚餐" in result["summary"]


def test_task_list_delegates_to_kernel(monkeypatch):
    class FakeKernel:
        def __init__(self):
            self.kwargs = None

        def list_tasks(self, **kwargs):
            self.kwargs = kwargs
            now = datetime.now(timezone.utc)
            return [
                TaskRecord(
                    id="task-1",
                    subject_id="default",
                    goal_id="goal-1",
                    title="记录晚餐",
                    description=None,
                    status="pending",
                    due_at=None,
                    metadata={},
                    created_at=now,
                    updated_at=now,
                )
            ]

    kernel = FakeKernel()
    monkeypatch.setattr(mcp_server, "_cognitive_kernel", lambda: kernel)

    result = mcp_server.task_list(
        subject_id="default",
        goal_id="goal-1",
        status="pending",
        limit=5,
    )

    assert kernel.kwargs == {
        "subject_id": "default",
        "goal_id": "goal-1",
        "status": "pending",
        "limit": 5,
    }
    assert result["object_ids"] == ["task-1"]


def test_task_update_delegates_to_kernel(monkeypatch):
    class FakeKernel:
        def __init__(self):
            self.kwargs = None

        def update_task(self, **kwargs):
            self.kwargs = kwargs
            now = datetime.now(timezone.utc)
            return TaskRecord(
                id="task-1",
                subject_id="default",
                goal_id="goal-1",
                title="记录晚餐",
                description=None,
                status="completed",
                due_at=None,
                metadata={},
                created_at=now,
                updated_at=now,
            )

    kernel = FakeKernel()
    monkeypatch.setattr(mcp_server, "_cognitive_kernel", lambda: kernel)

    result = mcp_server.task_update(
        subject_id="default",
        task_id="task-1",
        status="completed",
    )

    assert kernel.kwargs == {
        "subject_id": "default",
        "task_id": "task-1",
        "status": "completed",
        "title": None,
        "description": None,
        "due_at": None,
    }
    assert result["object_ids"] == ["task-1"]
    assert "status=completed" in result["summary"]


def test_current_time_returns_local_time_with_offset(monkeypatch):
    monkeypatch.setenv("RELINK_TIMEZONE", "Asia/Shanghai")

    from relink.mcp_server import current_time

    result = current_time()

    assert result["timezone"] == "Asia/Shanghai"
    assert result["utc_offset"] == "+08:00"
    assert result["date"] in result["iso"]
    assert result["time"] in result["iso"]
    assert len(result["time"]) == 8


def test_current_time_uses_default_timezone(monkeypatch):
    monkeypatch.delenv("RELINK_TIMEZONE", raising=False)

    from relink.mcp_server import current_time

    result = current_time()

    assert result["timezone"] == "Asia/Shanghai"


def test_mcp_kernel_uses_configured_embedding_provider(monkeypatch):
    class SettingsWithEmbeddings:
        database_url = "postgresql+psycopg://relink:password@localhost:5432/relink"
        embedding_config = EmbeddingConfig(
            base_url="https://embedding.example/v1",
            api_key="test-key",
            model="test-model",
        )

    monkeypatch.setattr(mcp_server, "_kernel", None)
    monkeypatch.setattr(mcp_server, "_kernel_url", None)
    monkeypatch.setattr(mcp_server, "Settings", SettingsWithEmbeddings)
    monkeypatch.setattr(mcp_server, "_storage_engine", lambda: object())

    kernel = mcp_server._cognitive_kernel()

    assert isinstance(
        kernel.embedding_provider,
        OpenAICompatibleEmbeddingProvider,
    )
    assert kernel.embedding_provider.model == "test-model"


def test_mcp_kernel_omits_embedding_provider_without_configuration(monkeypatch):
    class KeywordOnlySettings:
        database_url = "postgresql+psycopg://relink:password@localhost:5432/relink"
        embedding_config = None

    monkeypatch.setattr(mcp_server, "_kernel", None)
    monkeypatch.setattr(mcp_server, "_kernel_url", None)
    monkeypatch.setattr(mcp_server, "Settings", KeywordOnlySettings)
    monkeypatch.setattr(mcp_server, "_storage_engine", lambda: object())

    assert mcp_server._cognitive_kernel().embedding_provider is None
