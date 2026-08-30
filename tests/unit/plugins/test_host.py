from __future__ import annotations

import asyncio

from mcp.server.mcpserver import MCPServer

from relink.plugins.host import PluginHost
from relink.plugins.protocol import PackContext, PackInstallationRecord, PackManifest
from relink.plugins.registry import StaticPackRegistry


class MemoryPackInstallationRepository:
    def __init__(self, records: list[PackInstallationRecord]) -> None:
        self.records = records

    def list_enabled_pack_ids(self) -> set[str]:
        return {
            record.pack_id
            for record in self.records
            if record.enabled
        }

    def list_enabled_installations(self) -> list[PackInstallationRecord]:
        return [
            record
            for record in self.records
            if record.enabled
        ]


class ToolPack:
    manifest = PackManifest(
        pack_id="test.tools",
        name="Tool Pack",
        version="1.0.0",
        description="Registers one test MCP tool.",
    )

    def register_mcp_tools(self, server, context: PackContext) -> None:
        @server.tool(
            name="plugin_echo",
            description="Echo text through a test plugin.",
            structured_output=True,
        )
        def plugin_echo(text: str) -> dict[str, str]:
            return {"text": text}


def test_host_registers_tools_for_enabled_packs_only():
    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=StaticPackRegistry([ToolPack()]),
        installations=MemoryPackInstallationRepository(
            [
                PackInstallationRecord(
                    pack_id="test.tools",
                    package_name="relink-pack-test",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=True,
                    configuration={},
                )
            ]
        ),
        context=PackContext(kernel=object()),
    )

    host.register_enabled_pack_tools(server)

    tools = asyncio.run(server.list_tools())
    assert [tool.name for tool in tools] == ["plugin_echo"]


def test_host_skips_disabled_packs():
    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=StaticPackRegistry([ToolPack()]),
        installations=MemoryPackInstallationRepository(
            [
                PackInstallationRecord(
                    pack_id="test.tools",
                    package_name="relink-pack-test",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=False,
                    configuration={},
                )
            ]
        ),
        context=PackContext(kernel=object()),
    )

    host.register_enabled_pack_tools(server)

    assert asyncio.run(server.list_tools()) == []


def test_host_passes_pack_configuration_to_enabled_pack():
    class ConfigPack:
        manifest = PackManifest(
            pack_id="test.config",
            name="Config Pack",
            version="1.0.0",
            description="Captures configuration.",
        )

        def __init__(self) -> None:
            self.configuration = None

        def register_mcp_tools(self, server, context: PackContext) -> None:
            self.configuration = context.configuration

    pack = ConfigPack()
    host = PluginHost(
        registry=StaticPackRegistry([pack]),
        installations=MemoryPackInstallationRepository(
            [
                PackInstallationRecord(
                    pack_id="test.config",
                    package_name="relink-pack-config",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=True,
                    configuration={"timezone": "Asia/Shanghai"},
                )
            ]
        ),
        context=PackContext(kernel=object()),
    )

    host.register_enabled_pack_tools(MCPServer(name="test", version="0.1.0"))

    assert pack.configuration == {"timezone": "Asia/Shanghai"}


def test_host_reports_registration_error_without_stopping_other_packs():
    class BrokenPack:
        manifest = PackManifest(
            pack_id="test.broken",
            name="Broken Pack",
            version="1.0.0",
            description="Raises during registration.",
        )

        def register_mcp_tools(self, server, context: PackContext) -> None:
            raise RuntimeError("bad registration")

    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=StaticPackRegistry([BrokenPack(), ToolPack()]),
        installations=MemoryPackInstallationRepository(
            [
                PackInstallationRecord(
                    pack_id="test.broken",
                    package_name="relink-pack-broken",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=True,
                    configuration={},
                ),
                PackInstallationRecord(
                    pack_id="test.tools",
                    package_name="relink-pack-test",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=True,
                    configuration={},
                ),
            ]
        ),
        context=PackContext(kernel=object()),
    )

    host.register_enabled_pack_tools(server)

    tools = asyncio.run(server.list_tools())
    assert [tool.name for tool in tools] == ["plugin_echo"]
    assert host.errors[0].entry_point == "test.broken"
    assert host.errors[0].message == (
        "failed to register Pack test.broken: bad registration"
    )


def test_host_registers_one_pack_only_once():
    class CountingPack(ToolPack):
        def __init__(self) -> None:
            self.calls = 0

        def register_mcp_tools(self, server, context: PackContext) -> None:
            self.calls += 1
            super().register_mcp_tools(server, context)

    pack = CountingPack()
    server = MCPServer(name="test", version="0.1.0")
    host = PluginHost(
        registry=StaticPackRegistry([pack]),
        installations=MemoryPackInstallationRepository(
            [
                PackInstallationRecord(
                    pack_id="test.tools",
                    package_name="relink-pack-test",
                    package_version="1.0.0",
                    source="local",
                    source_revision=None,
                    enabled=True,
                    configuration={},
                )
            ]
        ),
        context=PackContext(kernel=object()),
    )

    assert host.register_pack_tools("test.tools", server) is True
    assert host.register_pack_tools("test.tools", server) is True

    assert pack.calls == 1
    assert [tool.name for tool in asyncio.run(server.list_tools())] == [
        "plugin_echo"
    ]
