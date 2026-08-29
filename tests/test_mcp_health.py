import asyncio

import pytest
from pydantic import ValidationError

import relink.mcp_server as mcp_server
from relink.integrations.openai_embeddings import OpenAICompatibleEmbeddingProvider
from relink.mcp_server import HealthNutritionInput, HealthProfileInput
from relink.mcp_server import health_status, server
from relink.settings import EmbeddingConfig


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
        "cognitive_capture",
        "cognitive_search",
        "cognitive_related",
        "cognitive_get",
        "idea_capture",
        "idea_feasibility",
        "idea_related",
        "goal_create",
        "goal_update",
        "health_log",
        "health_check",
    ]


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


def test_goal_create_exposes_explicit_profile_schema():
    tools = asyncio.run(server.list_tools())
    goal_tool = next(tool for tool in tools if tool.name == "goal_create")
    profile = _schema_for_property(goal_tool.input_schema, "profile")

    assert profile["additionalProperties"] is False
    assert profile["required"] == [
        "age",
        "sex",
        "height_cm",
        "weight_kg",
        "activity_level",
        "health_goal",
        "dietary_constraints",
    ]


def _schema_for_property(input_schema, property_name):
    schema = input_schema["properties"][property_name]
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        return input_schema["$defs"][name]
    for option in schema.get("anyOf", []):
        if "$ref" in option:
            name = option["$ref"].rsplit("/", 1)[-1]
            return input_schema["$defs"][name]
    raise AssertionError(f"property {property_name} is not a model schema")


def test_health_profile_input_rejects_unknown_profile_fields():
    with pytest.raises(ValidationError):
        HealthProfileInput(
            age=30,
            sex="male",
            height_cm=175,
            weight_kg=78,
            activity_level="moderate",
            health_goal="fat_loss",
            diet_restrictions=[],
        )


def test_health_log_exposes_explicit_nutrition_schema():
    tools = asyncio.run(server.list_tools())
    health_log_tool = next(tool for tool in tools if tool.name == "health_log")
    nutrition = _schema_for_property(health_log_tool.input_schema, "nutrition")

    assert nutrition["additionalProperties"] is False
    assert set(nutrition["properties"]) == {
        "calories",
        "protein_g",
        "carbs_g",
        "fat_g",
    }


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


def test_health_nutrition_input_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        HealthNutritionInput(calories_kcal=450, protein_g=25)
