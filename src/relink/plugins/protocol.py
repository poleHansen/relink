from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from mcp.server.mcpserver import MCPServer

from relink.kernel.services import CognitiveKernel


@dataclass(frozen=True)
class PackManifest:
    pack_id: str
    name: str
    version: str
    description: str


@dataclass(frozen=True)
class PackContext:
    kernel: CognitiveKernel
    configuration: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PackInstallationRecord:
    pack_id: str
    package_name: str
    package_version: str
    source: str
    source_revision: str | None
    enabled: bool
    configuration: dict[str, Any]


class RelinkPack(Protocol):
    manifest: PackManifest

    def register_mcp_tools(
        self,
        server: MCPServer,
        context: PackContext,
    ) -> None:
        ...


class PackFactory(Protocol):
    def __call__(self) -> RelinkPack:
        ...


class PackInstallationRepository(Protocol):
    def list_installations(self) -> list[PackInstallationRecord]:
        ...

    def list_enabled_pack_ids(self) -> set[str]:
        ...

    def list_enabled_installations(self) -> list[PackInstallationRecord]:
        ...

    def save_installation(self, record: PackInstallationRecord) -> None:
        ...
