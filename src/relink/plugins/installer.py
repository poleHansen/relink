from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
import subprocess
import sys
from collections.abc import Callable

from .catalog import PackCatalog, PackCatalogDocument
from .protocol import PackInstallationRecord


class PackInstallationError(RuntimeError):
    """Raised when an official Pack cannot be installed or validated."""


@dataclass(frozen=True)
class PackInstallResult:
    pack_id: str
    installed: bool
    enabled: bool
    message: str


class PackInstaller:
    def __init__(
        self,
        *,
        catalog_loader: Callable[[], PackCatalogDocument],
        registry,
        installations,
        host,
        server,
        interpreter: str = sys.executable,
        run_command: Callable[..., object] = subprocess.run,
        distribution_version: Callable[[str], str] = version,
    ) -> None:
        self.catalog_loader = catalog_loader
        self.registry = registry
        self.installations = installations
        self.host = host
        self.server = server
        self.interpreter = interpreter
        self.run_command = run_command
        self.distribution_version = distribution_version

    def install(self, pack_id: str) -> PackInstallResult:
        catalog = self.catalog_loader()
        pack = catalog.get(pack_id)
        if pack is None:
            raise PackInstallationError(f"unknown official Pack: {pack_id}")

        existing = next(
            (
                record
                for record in self.installations.list_installations()
                if record.pack_id == pack_id
            ),
            None,
        )
        if existing is not None and existing.enabled:
            return PackInstallResult(
                pack_id=pack_id,
                installed=True,
                enabled=True,
                message="Pack is already installed and enabled.",
            )

        self._run_install(pack)
        self._validate_distribution(pack)
        discovered = self._find_pack(pack)
        self._validate_manifest(pack, discovered.manifest)

        disabled_record = self._installation_record(pack, existing, enabled=False)
        self.installations.save_installation(disabled_record)
        if not self.host.register_pack_tools(
            pack_id,
            self.server,
            installation=disabled_record,
        ):
            return PackInstallResult(
                pack_id=pack_id,
                installed=True,
                enabled=False,
                message="Pack installed but could not be registered.",
            )

        enabled_record = self._installation_record(pack, existing, enabled=True)
        self.installations.save_installation(enabled_record)
        return PackInstallResult(
            pack_id=pack_id,
            installed=True,
            enabled=True,
            message="Pack installed, enabled, and loaded.",
        )

    def _run_install(self, pack: PackCatalog) -> None:
        command = [
            self.interpreter,
            "-m",
            "pip",
            "install",
            pack.install_source(),
        ]
        try:
            result = self.run_command(
                command,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError as exc:
            raise PackInstallationError(f"failed to run Pack installer: {exc}") from exc
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
            raise PackInstallationError(f"Pack installation failed: {detail}")

    def _find_pack(self, catalog: PackCatalog):
        packs = self.registry.discover()
        pack = next(
            (pack for pack in packs if pack.manifest.pack_id == catalog.pack_id),
            None,
        )
        if pack is None:
            raise PackInstallationError(
                f"installed Pack {catalog.pack_id} was not discovered"
            )
        return pack

    def _validate_distribution(self, pack: PackCatalog) -> None:
        try:
            installed_version = self.distribution_version(pack.package_name)
        except PackageNotFoundError as exc:
            raise PackInstallationError(
                f"installed Pack distribution was not found: {pack.package_name}"
            ) from exc
        if installed_version != pack.version:
            raise PackInstallationError(
                "installed Pack distribution does not match the official catalog"
            )

    @staticmethod
    def _validate_manifest(pack: PackCatalog, manifest) -> None:
        if manifest.pack_id != pack.pack_id or manifest.version != pack.version:
            raise PackInstallationError(
                "installed Pack manifest does not match the official catalog"
            )

    @staticmethod
    def _installation_record(
        pack: PackCatalog,
        existing: PackInstallationRecord | None,
        *,
        enabled: bool,
    ) -> PackInstallationRecord:
        return PackInstallationRecord(
            pack_id=pack.pack_id,
            package_name=pack.package_name,
            package_version=pack.version,
            source=pack.install_source(),
            source_revision=pack.repository_revision,
            enabled=enabled,
            configuration=(
                {} if existing is None else dict(existing.configuration)
            ),
        )
