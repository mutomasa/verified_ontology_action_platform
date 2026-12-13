"""統合テスト用 DB。デモ用 DB とは別の `<POSTGRES_DB>_test` を作って使う。

PostgreSQL が停止していれば skip せずエラーになる。データ投入は管理用 seed 経路を使い、
テストから業務テーブルを直接更新しない。
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from backend.repositories.postgres import PostgresRepository, reset_database, seed_database
from backend.services.action_gateway import ActionGateway, StaticTokenActorResolver
from backend.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "yaml_demo"
TOKENS = {"manager-token": "A001", "buyer-token": "A004", "ghost-token": "A404"}


def _ensure_database(settings: Settings, name: str) -> None:
    admin = create_engine(settings.postgres_url(), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        )
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine():
    settings = Settings()
    name = f"{settings.postgres_db}_test"
    _ensure_database(settings, name)
    engine = create_engine(settings.postgres_url(name))
    config = Config(ROOT / "alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def seeded(engine, ontology):
    """指定した snapshot を投入した Repository を返す関数。"""

    def _seed(snapshot):
        reset_database(engine, SCHEMA)
        seed_database(engine, SCHEMA, snapshot, ontology, sources=())
        return PostgresRepository(engine, SCHEMA)

    return _seed


@pytest.fixture
def repository(seeded, seed_snapshot):
    return seeded(seed_snapshot)


@pytest.fixture
def make_gateway(ontology):
    def _make(repository):
        return ActionGateway(
            pattern_id="yaml-pg", ontology=ontology, repository=repository,
            actors=StaticTokenActorResolver(TOKENS),
        )

    return _make


@pytest.fixture
def action_logs(engine):
    def _read():
        with engine.connect() as connection:
            rows = connection.execute(text(f"SELECT * FROM {SCHEMA}.action_log ORDER BY id"))
            return [dict(row) for row in rows.mappings()]

    return _read
