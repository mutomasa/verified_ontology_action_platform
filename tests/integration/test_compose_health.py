"""compose で起動した DB への接続確認。DB が停止していれば skip せず失敗する。"""

import pytest

from backend.api.probes import build_probes
from backend.settings import Settings

EXPECTED = ["postgres", "neo4j-owl", "neo4j-yaml", "neo4j-schema"]
PROBES = {probe.name: probe for probe in build_probes(Settings())}


def test_all_databases_have_a_probe():
    assert list(PROBES) == EXPECTED


@pytest.mark.parametrize("name", EXPECTED)
def test_database_is_reachable(name):
    PROBES[name].check()
