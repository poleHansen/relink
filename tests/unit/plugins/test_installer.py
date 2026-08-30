from __future__ import annotations

from dataclasses import dataclass
import sys

import pytest

from relink.plugins.catalog import PackCatalog, PackCatalogDocument
from relink.plugins.installer import PackInstallationError, PackInstaller
from relink.plugins.protocol import PackInstallationRecord, PackManifest


def make_catalog() -> PackCatalogDocument:
    pack = PackCatalog(
        pack_id="test.pack",
        name="Test Pack",
        package_name="relink-pack-test",
        version="1.0.0",
        description="A test pack.",
        subdirectory="packs/test",
        repository_url="https://github.com/example/relink-plugins.git",
        repository_revision="main",
    )
    return PackCatalogDocument(
        repository_url=pack.repository_url,
        repository_revision=pack.repository_revision,
        packs=(pack,),
    )


class TestPack:
    manifest = PackManifest(
        pack_id="test.pack",
        name="Test Pack",
        version="1.0.0",
        description="A test pack.",
    )

    def register_mcp_tools(self, server, context) -> None:
        pass


class MemoryInstallations:
    def __init__(self, records: list[PackInstallationRecord] | None = None):
        self.records = list(records or [])
        self.saved: list[PackInstallationRecord] = []

    def list_installations(self) -> list[PackInstallationRecord]:
        return list(self.records)

    def list_enabled_installations(self) -> list[PackInstallationRecord]:
        return [record for record in self.records if record.enabled]

    def save_installation(self, record: PackInstallationRecord) -> None:
        self.saved.append(record)
        self.records = [
            existing
            for existing in self.records
            if existing.pack_id != record.pack_id
        ] + [record]


class MemoryRegistry:
    errors: list[object] = []

    def __init__(self, packs):
        self.packs = list(packs)

    def discover(self):
        return list(self.packs)


class FakeHost:
    def __init__(self, result: bool = True):
        self.result = result
        self.calls: list[str] = []

    def register_pack_tools(self, pack_id, server, installation=None) -> bool:
        self.calls.append(pack_id)
        return self.result


@dataclass
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


def test_installer_installs_validates_enables_and_registers_pack():
    installations = MemoryInstallations()
    registry = MemoryRegistry([TestPack()])
    host = FakeHost()
    commands: list[list[str]] = []

    def run(command, **kwargs):
        commands.append(command)
        return CommandResult(returncode=0)

    installer = PackInstaller(
        catalog_loader=make_catalog,
        registry=registry,
        installations=installations,
        host=host,
        server=object(),
        interpreter=sys.executable,
        run_command=run,
        distribution_version=lambda package_name: "1.0.0",
    )

    result = installer.install("test.pack")

    assert result.enabled is True
    assert commands == [
        [sys.executable, "-m", "pip", "install", make_catalog().packs[0].install_source()]
    ]
    assert host.calls == ["test.pack"]
    assert installations.records[0].enabled is True
    assert [record.enabled for record in installations.saved] == [False, True]


def test_installer_does_not_enable_pack_when_install_command_fails():
    installations = MemoryInstallations()

    def run(command, **kwargs):
        return CommandResult(returncode=1, stderr="pip failed")

    installer = PackInstaller(
        catalog_loader=make_catalog,
        registry=MemoryRegistry([TestPack()]),
        installations=installations,
        host=FakeHost(),
        server=object(),
        run_command=run,
    )

    with pytest.raises(PackInstallationError, match="pip failed"):
        installer.install("test.pack")

    assert installations.saved == []


def test_installer_does_not_enable_pack_when_manifest_does_not_match_catalog():
    class WrongPack:
        manifest = PackManifest(
            pack_id="test.pack",
            name="Wrong Pack",
            version="9.9.9",
            description="Wrong.",
        )

        def register_mcp_tools(self, server, context) -> None:
            pass

    installations = MemoryInstallations()
    installer = PackInstaller(
        catalog_loader=make_catalog,
        registry=MemoryRegistry([WrongPack()]),
        installations=installations,
        host=FakeHost(),
        server=object(),
        run_command=lambda command, **kwargs: CommandResult(returncode=0),
        distribution_version=lambda package_name: "1.0.0",
    )

    with pytest.raises(PackInstallationError, match="manifest"):
        installer.install("test.pack")

    assert installations.saved == []


def test_installer_rejects_installed_distribution_version_mismatch():
    installations = MemoryInstallations()
    installer = PackInstaller(
        catalog_loader=make_catalog,
        registry=MemoryRegistry([TestPack()]),
        installations=installations,
        host=FakeHost(),
        server=object(),
        run_command=lambda command, **kwargs: CommandResult(returncode=0),
        distribution_version=lambda package_name: "9.9.9",
    )

    with pytest.raises(PackInstallationError, match="distribution"):
        installer.install("test.pack")

    assert installations.saved == []


def test_installer_skips_reinstall_for_enabled_pack():
    existing = PackInstallationRecord(
        pack_id="test.pack",
        package_name="relink-pack-test",
        package_version="1.0.0",
        source="local",
        source_revision=None,
        enabled=True,
        configuration={},
    )
    installations = MemoryInstallations([existing])
    host = FakeHost()
    called = False

    def run(command, **kwargs):
        nonlocal called
        called = True
        return CommandResult(returncode=0)

    installer = PackInstaller(
        catalog_loader=make_catalog,
        registry=MemoryRegistry([TestPack()]),
        installations=installations,
        host=host,
        server=object(),
        run_command=run,
        distribution_version=lambda package_name: "1.0.0",
    )

    result = installer.install("test.pack")

    assert result.enabled is True
    assert called is False
    assert host.calls == []
    assert installations.saved == []
