from __future__ import annotations

from dataclasses import replace

from mcp.server.mcpserver import MCPServer

from .protocol import PackContext, PackInstallationRepository
from .registry import PackLoadError, PackRegistry


class PluginHost:
    def __init__(
        self,
        *,
        registry: PackRegistry,
        installations: PackInstallationRepository,
        context: PackContext,
    ) -> None:
        self.registry = registry
        self.installations = installations
        self.context = context
        self.errors: list[PackLoadError] = []

    def register_enabled_pack_tools(self, server: MCPServer) -> None:
        enabled_installations = {
            record.pack_id: record
            for record in self.installations.list_enabled_installations()
        }
        packs = self.registry.discover()
        errors = list(self.registry.errors)
        for pack in packs:
            installation = enabled_installations.get(pack.manifest.pack_id)
            if installation is None:
                continue
            pack_context = replace(
                self.context,
                configuration=dict(installation.configuration),
            )
            try:
                pack.register_mcp_tools(server, pack_context)
            except Exception as exc:  # noqa: BLE001
                errors.append(
                    PackLoadError(
                        entry_point=pack.manifest.pack_id,
                        message=(
                            "failed to register Pack "
                            f"{pack.manifest.pack_id}: {exc}"
                        ),
                    )
                )
        self.errors = errors
