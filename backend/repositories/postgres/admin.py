"""管理者専用の seed / reset。通常の Action 経路（Action Gateway）からは使わない。

Gateway と同じ domain_lock を獲得してから書き込む。
"""

from sqlalchemy import Connection, Engine, delete, insert, select

from backend.domain.snapshot import Snapshot, check_integrity
from backend.ontology.ir import OntologyIR, spec_hash
from backend.ontology.yaml_loader.reader import SourceFile
from backend.repositories.postgres import tables
from backend.repositories.postgres.repository import bind_schema, lock_domain


class AlreadySeededError(RuntimeError):
    pass


def seed_database(
    engine: Engine, schema: str, snapshot: Snapshot, ontology: OntologyIR,
    sources: tuple[SourceFile, ...],
) -> None:
    check_integrity(snapshot)
    with bind_schema(engine, schema).begin() as connection:
        lock_domain(connection)
        _require_empty(connection)
        _insert_snapshot(connection, snapshot)
        _insert(connection, tables.ontology_artifact, [
            {"path": s.name, "content": s.content, "sha256": s.sha256,
             "spec_hash": spec_hash(ontology)}
            for s in sources
        ])


def reset_database(engine: Engine, schema: str) -> None:
    """domain_lock 以外の全行を削除する。seed し直さない。"""
    with bind_schema(engine, schema).begin() as connection:
        lock_domain(connection)
        for table in reversed(_deletable_tables()):
            connection.execute(delete(table))


def _deletable_tables():
    """外部キーを満たす挿入順。削除は逆順に行う。"""
    entities = [table for table, _ in tables.ENTITY_TABLES.values()]
    return [*entities, tables.actor, tables.actor_role, tables.assignment,
            tables.action_log, tables.ontology_artifact]


def _require_empty(connection: Connection) -> None:
    for table in _deletable_tables():
        if connection.execute(select(table).limit(1)).first() is not None:
            raise AlreadySeededError(f"{table.name} に既存データがあります")


def _insert(connection: Connection, table, rows: list[dict]) -> None:
    if rows:
        connection.execute(insert(table), rows)


def _insert_snapshot(connection: Connection, snapshot: Snapshot) -> None:
    for name, (table, _) in tables.ENTITY_TABLES.items():
        _insert(connection, table, [e.model_dump() for e in getattr(snapshot, name)])
    _insert(connection, tables.actor,
            [a.model_dump(exclude={"role_ids"}) for a in snapshot.actors])
    _insert(connection, tables.actor_role,
            [{"actor_id": a.id, "role_id": r} for a in snapshot.actors for r in a.role_ids])
    _insert(connection, tables.assignment, [a.model_dump() for a in snapshot.assignments])
