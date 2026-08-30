from __future__ import annotations

import asyncio

from relink.mcp_server import server


def test_core_mcp_server_does_not_register_idea_tools_without_plugin():
    tool_names = [tool.name for tool in asyncio.run(server.list_tools())]

    assert "idea_capture" not in tool_names
    assert "idea_feasibility" not in tool_names
    assert "idea_related" not in tool_names
