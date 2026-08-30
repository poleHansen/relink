from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
import tomllib
from urllib.parse import quote
from urllib.request import urlopen


class CatalogError(ValueError):
    """Raised when the official Pack catalog is unavailable or invalid."""


@dataclass(frozen=True)
class PackCatalog:
    pack_id: str
    name: str
    package_name: str
    version: str
    description: str
    subdirectory: str
    repository_url: str
    repository_revision: str

    def install_source(self) -> str:
        return (
            f"git+{self.repository_url}@{self.repository_revision}"
            f"#subdirectory={quote(self.subdirectory, safe='/')}"
        )


@dataclass(frozen=True)
class PackCatalogDocument:
    repository_url: str
    repository_revision: str
    packs: tuple[PackCatalog, ...]

    def get(self, pack_id: str) -> PackCatalog | None:
        return next((pack for pack in self.packs if pack.pack_id == pack_id), None)


def _required_string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CatalogError(f"{path} must be a non-empty string")
    return value.strip()


def parse_catalog(text: str) -> PackCatalogDocument:
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise CatalogError(f"invalid catalog TOML: {exc}") from exc

    repository = raw.get("repository")
    if not isinstance(repository, dict):
        raise CatalogError("repository must be a table")
    repository_url = _required_string(repository.get("url"), "repository.url")
    repository_revision = _required_string(
        repository.get("revision"), "repository.revision"
    )

    raw_packs = raw.get("packs")
    if not isinstance(raw_packs, list):
        raise CatalogError("packs must be an array of tables")

    packs: list[PackCatalog] = []
    seen_ids: set[str] = set()
    fields = (
        "pack_id",
        "name",
        "package_name",
        "version",
        "description",
        "subdirectory",
    )
    for index, raw_pack in enumerate(raw_packs):
        if not isinstance(raw_pack, dict):
            raise CatalogError(f"packs[{index}] must be a table")
        values = {
            field: _required_string(raw_pack.get(field), f"packs[{index}].{field}")
            for field in fields
        }
        pack_id = values["pack_id"]
        if pack_id in seen_ids:
            raise CatalogError(f"duplicate pack_id: {pack_id}")
        seen_ids.add(pack_id)
        packs.append(
            PackCatalog(
                **values,
                repository_url=repository_url,
                repository_revision=repository_revision,
            )
        )

    return PackCatalogDocument(
        repository_url=repository_url,
        repository_revision=repository_revision,
        packs=tuple(packs),
    )


def load_catalog(
    url: str,
    *,
    opener: Callable[..., Any] = urlopen,
) -> PackCatalogDocument:
    try:
        with opener(url, timeout=10) as response:
            content = response.read()
    except Exception as exc:  # noqa: BLE001
        raise CatalogError(f"failed to fetch Pack catalog: {exc}") from exc
    if isinstance(content, bytes):
        content = content.decode("utf-8")
    return parse_catalog(content)
