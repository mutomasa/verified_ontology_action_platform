"""共通 fixture。ファイル由来の snapshot は毎回読み直し、テスト間で共有しない。"""

import json
from pathlib import Path

import pytest

from backend.domain.snapshot import Snapshot
from backend.ontology.yaml_loader import load_yaml_ontology

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def ontology():
    return load_yaml_ontology(ROOT / "ontology" / "yaml")


@pytest.fixture
def seed_snapshot():
    from scripts.seed.files import read_seed

    return read_seed(ROOT / "data" / "seed")


@pytest.fixture
def fixture_snapshot():
    def load(name: str) -> Snapshot:
        path = ROOT / "data" / "fixtures" / f"{name}.json"
        return Snapshot.model_validate(json.loads(path.read_text(encoding="utf-8")))

    return load
