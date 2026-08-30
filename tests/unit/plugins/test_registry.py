from __future__ import annotations

from dataclasses import dataclass

from relink.plugins.protocol import PackManifest
from relink.plugins.registry import (
    EntryPointPackRegistry,
    PackLoadError,
    StaticPackRegistry,
)


class WorkingPack:
    manifest = PackManifest(
        pack_id="test.pack",
        name="Test Pack",
        version="1.0.0",
        description="Test pack.",
    )

    def register_mcp_tools(self, server, context) -> None:
        pass


def test_static_registry_lists_loaded_packs():
    registry = StaticPackRegistry([WorkingPack()])

    packs = registry.discover()

    assert [pack.manifest.pack_id for pack in packs] == ["test.pack"]
    assert registry.errors == []


def test_entry_point_registry_reports_broken_pack_without_stopping_discovery():
    @dataclass(frozen=True)
    class FakeEntryPoint:
        name: str
        value: str
        factory: object

        def load(self):
            if isinstance(self.factory, BaseException):
                raise self.factory
            return self.factory

    def create_pack():
        return WorkingPack()

    registry = EntryPointPackRegistry(
        entry_points=[
            FakeEntryPoint(
                name="broken",
                value="broken.module:create_pack",
                factory=RuntimeError("boom"),
            ),
            FakeEntryPoint(
                name="working",
                value="working.module:create_pack",
                factory=create_pack,
            ),
        ]
    )

    packs = registry.discover()

    assert [pack.manifest.pack_id for pack in packs] == ["test.pack"]
    assert registry.errors == [
        PackLoadError(
            entry_point="broken",
            message="failed to load Pack entry point broken: boom",
        )
    ]


def test_entry_point_registry_reports_incompatible_pack():
    @dataclass(frozen=True)
    class FakeEntryPoint:
        name: str
        value: str
        factory: object

        def load(self):
            return self.factory

    registry = EntryPointPackRegistry(
        entry_points=[
            FakeEntryPoint(
                name="invalid",
                value="invalid.module:create_pack",
                factory=lambda: object(),
            )
        ]
    )

    assert registry.discover() == []
    assert registry.errors == [
        PackLoadError(
            entry_point="invalid",
            message=(
                "failed to load Pack entry point invalid: "
                "pack is missing manifest or register_mcp_tools"
            ),
        )
    ]


def test_entry_point_registry_reports_malformed_manifest():
    @dataclass(frozen=True)
    class FakeEntryPoint:
        name: str
        value: str
        factory: object

        def load(self):
            return self.factory

    class MalformedPack:
        manifest = object()

        def register_mcp_tools(self, server, context) -> None:
            pass

    registry = EntryPointPackRegistry(
        entry_points=[
            FakeEntryPoint(
                name="malformed",
                value="malformed.module:create_pack",
                factory=lambda: MalformedPack(),
            )
        ]
    )

    assert registry.discover() == []
    assert registry.errors == [
        PackLoadError(
            entry_point="malformed",
            message=(
                "failed to load Pack entry point malformed: "
                "pack manifest must be a PackManifest"
            ),
        )
    ]
