"""PostgreSQL の読み書きと管理用 seed / reset。"""

import pytest
from sqlalchemy import text

from backend.domain.snapshot import snapshot_hash
from backend.ontology.ir import spec_hash
from backend.ontology.yaml_loader import read_yaml_sources
from backend.repositories.postgres import (
    AlreadySeededError, PostgresRepository, reset_database, seed_database,
)
from tests.integration.conftest import ROOT, SCHEMA


def _load(repository):
    with repository.transaction() as tx:
        return tx.load_snapshot()


def test_database_snapshot_equals_the_seed_files(repository, seed_snapshot):
    assert _load(repository) == seed_snapshot
    assert snapshot_hash(_load(repository)) == snapshot_hash(seed_snapshot)


@pytest.mark.parametrize("name", ["small", "boundary"])
def test_fixtures_round_trip(seeded, fixture_snapshot, name):
    snapshot = fixture_snapshot(name)
    assert _load(seeded(snapshot)) == snapshot


def test_seed_refuses_to_overwrite(engine, repository, seed_snapshot, ontology):
    with pytest.raises(AlreadySeededError):
        seed_database(engine, SCHEMA, seed_snapshot, ontology, sources=())


def test_reset_removes_everything_and_does_not_reseed(engine, repository):
    reset_database(engine, SCHEMA)
    snapshot = _load(repository)
    assert all(not getattr(snapshot, name) for name in type(snapshot).model_fields)


def test_seed_works_again_after_reset(engine, repository, seed_snapshot, ontology):
    """reset が domain_lock 行を消さないこと（消えると以後の書込みが全て失敗する）。"""
    reset_database(engine, SCHEMA)
    seed_database(engine, SCHEMA, seed_snapshot, ontology, sources=())
    with PostgresRepository(engine, SCHEMA).transaction() as tx:
        tx.acquire_write_lock()


def test_seed_stores_ontology_sources(engine, ontology, seed_snapshot):
    sources = read_yaml_sources(ROOT / "ontology" / "yaml")
    reset_database(engine, SCHEMA)
    seed_database(engine, SCHEMA, seed_snapshot, ontology, sources)
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT path, content, sha256, spec_hash FROM yaml_demo.ontology_artifact")
        ).all()
    assert {tuple(row) for row in rows} == {
        (s.name, s.content, s.sha256, spec_hash(ontology)) for s in sources
    }


def test_inconsistent_snapshot_is_not_seeded(engine, seed_snapshot, ontology):
    reset_database(engine, SCHEMA)
    broken = seed_snapshot.model_copy(update={"suppliers": ()})
    with pytest.raises(ValueError, match="参照切れ"):
        seed_database(engine, SCHEMA, broken, ontology, sources=())
    assert _load(PostgresRepository(engine, SCHEMA)).persons == ()
