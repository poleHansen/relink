import asyncio

from relink.mcp_server import health_status, server


def test_health_status_reports_relink_service():
    assert health_status() == {
        "status": "ok",
        "service": "relink-cognitive",
    }


def test_mcp_server_exposes_health_check_tool():
    tools = asyncio.run(server.list_tools())

    assert [tool.name for tool in tools] == ["health_check"]
