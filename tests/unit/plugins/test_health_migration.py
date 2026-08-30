from __future__ import annotations

import importlib.util


def test_core_no_longer_contains_legacy_health_domain():
    assert importlib.util.find_spec("relink.domains.health") is None
