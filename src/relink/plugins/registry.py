from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Iterable, Protocol

from .protocol import PackFactory, PackManifest, RelinkPack


ENTRY_POINT_GROUP = "relink.packs"


@dataclass(frozen=True)
class PackLoadError:
    entry_point: str
    message: str


class PackRegistry(Protocol):
    errors: list[PackLoadError]

    def discover(self) -> list[RelinkPack]:
        ...


class StaticPackRegistry:
    def __init__(self, packs: Iterable[RelinkPack]) -> None:
        self._packs = list(packs)
        self.errors: list[PackLoadError] = []

    def discover(self) -> list[RelinkPack]:
        return list(self._packs)


class EntryPointPackRegistry:
    def __init__(self, entry_points: Iterable[object] | None = None) -> None:
        self._entry_points = entry_points
        self.errors: list[PackLoadError] = []

    def discover(self) -> list[RelinkPack]:
        self.errors = []
        packs: list[RelinkPack] = []
        for entry_point in self._load_entry_points():
            name = getattr(entry_point, "name", "<unknown>")
            try:
                factory = entry_point.load()
                packs.append(self._create_pack(factory))
            except Exception as exc:  # noqa: BLE001
                self.errors.append(
                    PackLoadError(
                        entry_point=str(name),
                        message=(
                            f"failed to load Pack entry point {name}: {exc}"
                        ),
                    )
                )
        return packs

    def _load_entry_points(self) -> list[object]:
        if self._entry_points is not None:
            return list(self._entry_points)
        discovered = entry_points()
        if hasattr(discovered, "select"):
            return list(discovered.select(group=ENTRY_POINT_GROUP))
        return list(discovered.get(ENTRY_POINT_GROUP, ()))

    @staticmethod
    def _create_pack(factory: PackFactory | RelinkPack) -> RelinkPack:
        pack = factory() if callable(factory) else factory
        if not hasattr(pack, "manifest") or not hasattr(pack, "register_mcp_tools"):
            raise TypeError("pack is missing manifest or register_mcp_tools")
        if not isinstance(pack.manifest, PackManifest):
            raise TypeError("pack manifest must be a PackManifest")
        return pack
