from __future__ import annotations

import asyncio

import relink.mcp_server as mcp_server
from relink.plugins.catalog import PackCatalog, PackCatalogDocument
from relink.plugins.installer import PackInstallResult, PackInstallationError
from relink.plugins.protocol import PackInstallationRecord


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


class FakeInstallations:
    def __init__(self, records: list[PackInstallationRecord]):
        self.records = records

    def list_installations(self) -> list[PackInstallationRecord]:
        return list(self.records)


class FakeHost:
    def __init__(self, installations):
        self.installations = installations


def test_pack_list_returns_catalog_and_installation_state(monkeypatch):
    record = PackInstallationRecord(
        pack_id="test.pack",
        package_name="relink-pack-test",
        package_version="1.0.0",
        source="local",
        source_revision=None,
        enabled=True,
        configuration={},
    )
    host = FakeHost(FakeInstallations([record]))
    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_plugin_host_instance", lambda: host)

    result = mcp_server.pack_list()

    assert result["status"] == "ok"
    assert result["packs"] == [
        {
            "pack_id": "test.pack",
            "name": "Test Pack",
            "package_name": "relink-pack-test",
            "version": "1.0.0",
            "description": "A test pack.",
            "installed": True,
            "enabled": True,
        }
    ]


def test_pack_install_rejects_unknown_pack_without_running_installer(monkeypatch):
    called = False

    class FakeInstaller:
        def install(self, pack_id):
            nonlocal called
            called = True

    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_pack_installer", lambda: FakeInstaller())

    result = asyncio.run(mcp_server.pack_install("missing.pack"))

    assert result["status"] == "error"
    assert called is False
    assert "test.pack" in result["summary"]


def test_pack_install_hot_loads_pack_without_restart(monkeypatch):
    class FakeInstaller:
        def install(self, pack_id):
            assert pack_id == "test.pack"
            return PackInstallResult(
                pack_id=pack_id,
                installed=True,
                enabled=True,
                message="Pack installed, enabled, and loaded.",
            )

    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_pack_installer", lambda: FakeInstaller())

    result = asyncio.run(mcp_server.pack_install("test.pack"))

    assert result == {
        "status": "ok",
        "pack_id": "test.pack",
        "installed": True,
        "enabled": True,
        "summary": "Pack installed, enabled, and loaded.",
        "refresh_required": True,
        "restart_required": False,
    }


def test_pack_install_returns_installation_error(monkeypatch):
    class FakeInstaller:
        def install(self, pack_id):
            raise PackInstallationError("pip failed")

    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_pack_installer", lambda: FakeInstaller())

    result = asyncio.run(mcp_server.pack_install("test.pack"))

    assert result["status"] == "error"
    assert result["summary"] == "pip failed"


def test_pack_catalog_uses_configured_revision_override(monkeypatch):
    class ConfiguredSettings:
        pack_catalog_url = "https://mirror.example/catalog.toml"
        pack_repository_revision = "v1.2.3"

    monkeypatch.setattr(mcp_server, "Settings", ConfiguredSettings)
    monkeypatch.setattr(mcp_server, "load_catalog", lambda url: make_catalog())

    catalog = mcp_server._pack_catalog()

    assert catalog.repository_revision == "v1.2.3"
    assert catalog.packs[0].repository_revision == "v1.2.3"


def test_pack_install_does_not_notify_when_pack_was_not_registered(monkeypatch):
    class FakeInstaller:
        def install(self, pack_id):
            return PackInstallResult(
                pack_id=pack_id,
                installed=True,
                enabled=False,
                message="Pack installed but could not be registered.",
            )

    class FakeContext:
        notified = False

        async def notify_tools_changed(self):
            self.notified = True

    context = FakeContext()
    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_pack_installer", lambda: FakeInstaller())

    result = asyncio.run(mcp_server.pack_install("test.pack", context))

    assert result["status"] == "error"
    assert result["refresh_required"] is False
    assert context.notified is False


def test_pack_install_sends_standard_tool_list_changed_notification(monkeypatch):
    class FakeSession:
        notified = False

        async def send_tool_list_changed(self):
            self.notified = True

    class FakeContext:
        def __init__(self):
            self.session = FakeSession()

        async def notify_tools_changed(self):
            raise AssertionError("internal subscription notification is not enough")

    class FakeInstaller:
        def install(self, pack_id):
            return PackInstallResult(
                pack_id=pack_id,
                installed=True,
                enabled=True,
                message="Pack installed, enabled, and loaded.",
            )

    context = FakeContext()
    monkeypatch.setattr(mcp_server, "_pack_catalog", make_catalog)
    monkeypatch.setattr(mcp_server, "_pack_installer", lambda: FakeInstaller())

    result = asyncio.run(mcp_server.pack_install("test.pack", context))

    assert result["refresh_required"] is False
    assert context.session.notified is True
