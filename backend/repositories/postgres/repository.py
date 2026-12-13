"""PostgreSQL 実装。1構成 = 1 schema。"""

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict

from sqlalchemy import Connection, Engine, insert, inspect, select

from backend.domain.entities import Actor, Assignment
from backend.domain.snapshot import Snapshot
from backend.repositories.base import ActionLogEntry
from backend.repositories.postgres import tables

LOCK_ID = "procurement"


class SchemaNotReadyError(RuntimeError):
    """schema または domain_lock 行がなく、安全に書き込めない。"""


def lock_domain(connection: Connection) -> None:
    """`SELECT ... FOR UPDATE`。行がなければロックできていないので拒否する。"""
    statement = select(tables.domain_lock.c.id).with_for_update()
    if connection.scalar(statement.where(tables.domain_lock.c.id == LOCK_ID)) is None:
        raise SchemaNotReadyError("domain_lock 行がありません")


def bind_schema(engine: Engine, schema: str) -> Engine:
    return engine.execution_options(schema_translate_map={None: schema})


class PostgresUnitOfWork:
    def __init__(self, connection: Connection):
        self._connection = connection

    def acquire_write_lock(self) -> None:
        lock_domain(self._connection)

    def load_snapshot(self) -> Snapshot:
        collections = {
            name: [entity(**row) for row in self._rows(table)]
            for name, (table, entity) in tables.ENTITY_TABLES.items()
        }
        assignments = [Assignment(**row) for row in self._rows(tables.assignment)]
        return Snapshot(**collections, actors=self._actors(), assignments=assignments)

    def has_request(self, request_id: str) -> bool:
        log = tables.action_log
        statement = select(log.c.id).where(log.c.request_id == request_id)
        return self._connection.scalar(statement) is not None

    def add_assignments(self, assignments: tuple[Assignment, ...]) -> None:
        if assignments:
            self._connection.execute(
                insert(tables.assignment), [a.model_dump() for a in assignments]
            )

    def append_action_log(self, entry: ActionLogEntry) -> None:
        self._connection.execute(insert(tables.action_log).values(**asdict(entry)))

    def _rows(self, table):
        return self._connection.execute(select(table)).mappings()

    def _actors(self) -> list[Actor]:
        roles = defaultdict(list)
        for row in self._rows(tables.actor_role):
            roles[row["actor_id"]].append(row["role_id"])
        return [Actor(**row, role_ids=roles[row["id"]]) for row in self._rows(tables.actor)]


class PostgresRepository:
    def __init__(self, engine: Engine, schema: str):
        self._engine = bind_schema(engine, schema)
        self._schema = schema

    @contextmanager
    def transaction(self) -> Iterator[PostgresUnitOfWork]:
        with self._engine.begin() as connection:
            if not inspect(connection).has_schema(self._schema):
                raise SchemaNotReadyError(f"schema {self._schema} がありません（make migrate）")
            yield PostgresUnitOfWork(connection)
