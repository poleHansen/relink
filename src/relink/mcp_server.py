from __future__ import annotations

from typing import TypedDict

from mcp.server.mcpserver import MCPServer


class HealthStatus(TypedDict):
    status: str
    service: str


server = MCPServer(
    name="relink-cognitive",
    version="0.1.0",
    description="Relink personal cognitive infrastructure.",
)


def health_status() -> HealthStatus:
    return {
        "status": "ok",
        "service": "relink-cognitive",
    }


@server.tool(
    name="health_check",
    description="Check that the Relink Cognitive MCP Server is available.",
    structured_output=True,
)
def health_check() -> HealthStatus:
    return health_status()


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
