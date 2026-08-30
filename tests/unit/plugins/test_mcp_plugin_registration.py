from __future__ import annotations

import asyncio
import logging

from mcp.server.mcpserver import MCPServer

import relink.mcp_server as mcp_server
from relink.plugins.host import PluginHost
from relink.plugins.protocol import PackContext, PackInstallationRecord, PackManifest
from relink.plugins.registry import (
    EntryPointPackRegistry,
    PackLoadError,
    StaticPackRegistry,
)


class MemoryPackInstallationRepository:
    def list_enabled_installations(self) -> list[PackInstallationRecord]:
        return [
            PackInstallationRecord(
                pack_id="test.mcp",
                package_name="relink-pack-test",
                package_version="1.0.0",
                source="local",
                source_revision=None,
                enabled=True,
                configuration={},
            )
        ]

    def list_enabled_pack_ids(self) -> set[str]:
        return {"test.mcp"}


class McpPack:
    manifest = PackManifest(
        pack_id="test.mcp",
        name="MCP Test Pack",
        version="1.0.0",
        description="Registers one MCP tool.",
    )

    def register_mcp_tools(self, server, context) -> None:
        @server.tool(
            name="test_plugin_tool",
            description="Tool registered from a Pack.",
            structured_output=True,
        )
        def test_plugin_tool() -> dict[str, str]:
            return {"status": "ok"}


def test_mcp_server_registers_enabled_pack_tools(monkeypatch):
    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=StaticPackRegistry([McpPack()]),
        installations=MemoryPackInstallationRepository(),
        context=PackContext(kernel=object()),
    )
    monkeypatch.setattr(mcp_server, "server", server)
    monkeypatch.setattr(mcp_server, "_plugins_registered", False)
    monkeypatch.setattr(mcp_server, "_storage_engine", lambda: object())
    monkeypatch.setattr(mcp_server, "_cognitive_kernel", lambda: object())
    monkeypatch.setattr(
        mcp_server,
        "create_plugin_host",
        lambda *, engine, kernel: host,
    )

    mcp_server.register_installed_pack_tools()

    tools = asyncio.run(server.list_tools())
    assert "test_plugin_tool" in [tool.name for tool in tools]


def test_mcp_server_logs_plugin_registration_errors(monkeypatch, caplog):
    class FakeHost:
        errors = [
            PackLoadError(
                entry_point="broken",
                message="failed to load Pack entry point broken: boom",
            )
        ]

        def register_enabled_pack_tools(self, server) -> None:
            pass

    host = FakeHost()
    monkeypatch.setattr(mcp_server, "_plugins_registered", False)
    monkeypatch.setattr(mcp_server, "_plugin_errors", [])
    monkeypatch.setattr(mcp_server, "_storage_engine", lambda: object())
    monkeypatch.setattr(mcp_server, "_cognitive_kernel", lambda: object())
    monkeypatch.setattr(
        mcp_server,
        "create_plugin_host",
        lambda *, engine, kernel: host,
    )

    with caplog.at_level(logging.WARNING):
        mcp_server.register_installed_pack_tools()

    assert mcp_server._plugin_errors == host.errors
    assert "failed to load Pack entry point broken: boom" in caplog.text


def test_mcp_server_starts_when_plugin_storage_is_unavailable(
    monkeypatch,
    caplog,
):
    monkeypatch.setattr(mcp_server, "_plugins_registered", False)
    monkeypatch.setattr(mcp_server, "_plugin_errors", [])
    monkeypatch.setattr(
        mcp_server,
        "_storage_engine",
        lambda: (_ for _ in ()).throw(RuntimeError("database offline")),
    )

    with caplog.at_level(logging.WARNING):
        mcp_server.register_installed_pack_tools()

    assert mcp_server._plugins_registered is True
    assert mcp_server._plugin_errors == [
        PackLoadError(
            entry_point="plugin_host",
            message="failed to initialize Plugin Host: database offline",
        )
    ]
    assert "failed to initialize Plugin Host: database offline" in caplog.text


def test_enabled_entry_point_pack_registers_mcp_tool():
    class FakeEntryPoint:
        name = "test_mcp"

        def load(self):
            return McpPack

    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=EntryPointPackRegistry([FakeEntryPoint()]),
        installations=MemoryPackInstallationRepository(),
        context=PackContext(kernel=object()),
    )

    host.register_enabled_pack_tools(server)

    tools = asyncio.run(server.list_tools())
    assert [tool.name for tool in tools] == ["test_plugin_tool"]
