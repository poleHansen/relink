import asyncio

from relink.mcp_server import health_status, server


def test_health_status_reports_relink_service():
    assert health_status() == {
        "status": "ok",
        "service": "relink-cognitive",
    }


def test_mcp_server_exposes_health_check_tool():
    tools = asyncio.run(server.list_tools())

    assert [tool.name for tool in tools] == [
        "service_health_check",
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
