from __future__ import annotations

import pytest

from relink.plugins.catalog import CatalogError, parse_catalog


VALID_CATALOG = """
[repository]
url = "https://github.com/example/relink-plugins.git"
revision = "main"

[[packs]]
pack_id = "ideas"
name = "Idea Pack"
package_name = "relink-pack-ideas"
version = "0.1.0"
description = "Official ideas."
subdirectory = "packs/ideas"
"""


def test_parse_catalog_returns_pack_metadata_and_official_install_source():
    catalog = parse_catalog(VALID_CATALOG)

    assert catalog.repository_url == "https://github.com/example/relink-plugins.git"
    assert catalog.repository_revision == "main"
    assert catalog.packs[0].pack_id == "ideas"
    assert catalog.packs[0].install_source() == (
        "git+https://github.com/example/relink-plugins.git@main"
        "#subdirectory=packs/ideas"
    )


def test_parse_catalog_rejects_duplicate_pack_ids():
    duplicate = VALID_CATALOG + """

[[packs]]
pack_id = "ideas"
name = "Another Idea Pack"
package_name = "relink-pack-ideas"
version = "0.1.0"
description = "Duplicate."
subdirectory = "packs/ideas"
"""

    with pytest.raises(CatalogError, match="duplicate pack_id: ideas"):
        parse_catalog(duplicate)


def test_parse_catalog_rejects_missing_pack_fields():
    invalid = VALID_CATALOG.replace('description = "Official ideas."\n', "")

    with pytest.raises(CatalogError, match=r"packs\[0\].description"):
        parse_catalog(invalid)
