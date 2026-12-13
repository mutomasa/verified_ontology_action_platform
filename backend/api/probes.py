"""依存サービスの疎通確認。失敗は例外で表す。"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from neo4j import GraphDatabase
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

from backend.settings import Settings

TIMEOUT_SECONDS = 3


@dataclass(frozen=True)
class Probe:
    name: str
    check: Callable[[], None]


def check_postgres(url: URL) -> None:
    engine = create_engine(
        url, poolclass=NullPool, connect_args={"connect_timeout": TIMEOUT_SECONDS}
    )
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def check_neo4j(uri: str, user: str, password: str) -> None:
    with GraphDatabase.driver(
        uri,
        auth=(user, password),
        connection_timeout=TIMEOUT_SECONDS,
        connection_acquisition_timeout=TIMEOUT_SECONDS,
    ) as driver:
        driver.verify_connectivity()


def build_probes(settings: Settings) -> tuple[Probe, ...]:
    password = settings.neo4j_password.get_secret_value()
    neo4j = (
        Probe(name, partial(check_neo4j, uri, settings.neo4j_user, password))
        for name, uri in settings.neo4j_uris().items()
    )
    return (Probe("postgres", partial(check_postgres, settings.postgres_url())), *neo4j)
