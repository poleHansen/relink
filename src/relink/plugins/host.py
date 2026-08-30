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
        self._registered_pack_ids: set[str] = set()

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
            self._register_pack(pack, installation, server, errors)
        self.errors = errors

    def register_pack_tools(
        self,
        pack_id: str,
        server: MCPServer,
        installation: object | None = None,
    ) -> bool:
        if pack_id in self._registered_pack_ids:
            return True

        if installation is None:
            installation = next(
                (
                    record
                    for record in self.installations.list_enabled_installations()
                    if record.pack_id == pack_id
                ),
                None,
            )
        if installation is None:
            self.errors = [
                PackLoadError(
                    entry_point=pack_id,
                    message=f"Pack {pack_id} is not enabled",
                )
            ]
            return False

        packs = self.registry.discover()
        errors = list(self.registry.errors)
        pack = next(
            (pack for pack in packs if pack.manifest.pack_id == pack_id),
            None,
        )
        if pack is None:
            errors.append(
                PackLoadError(
                    entry_point=pack_id,
                    message=f"Pack {pack_id} was not discovered",
                )
            )
            self.errors = errors
            return False

        registered = self._register_pack(pack, installation, server, errors)
        self.errors = errors
        return registered

    def _register_pack(
        self,
        pack,
        installation,
        server: MCPServer,
        errors: list[PackLoadError],
    ) -> bool:
        if pack.manifest.pack_id in self._registered_pack_ids:
            return True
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
            return False
        self._registered_pack_ids.add(pack.manifest.pack_id)
        return True
