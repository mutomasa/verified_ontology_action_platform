"""migration が作る物理スキーマ: IR との対応と、DB 側の最終防衛線（制約）。"""

import pytest
from pydantic.alias_generators import to_snake
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from backend.repositories.postgres import SchemaNotReadyError, PostgresRepository
from backend.repositories.postgres.tables import metadata
from tests.integration.conftest import SCHEMA

TABLES = {
    "Person": "person", "Skill": "skill", "Role": "role", "Department": "department",
    "Supplier": "supplier", "ProcurementCase": "procurement_case", "Task": "task",
    "Assignment": "assignment",
}


@pytest.mark.parametrize(("object_type", "table"), TABLES.items())
def test_columns_match_the_ontology(engine, ontology, object_type, table):
    """列名と NOT NULL が IR の属性名・必須と一致する。"""
    columns = {c["name"]: not c["nullable"] for c in inspect(engine).get_columns(table, SCHEMA)}
    declared = {
        to_snake(name): prop.required
        for name, prop in ontology.objects[object_type].properties.items()
    }
    assert columns == declared


def test_table_definitions_match_the_migration(engine):
    inspector = inspect(engine)
    actual = {t: {c["name"] for c in inspector.get_columns(t, SCHEMA)}
              for t in inspector.get_table_names(SCHEMA)}
    assert actual == {t.name: {c.name for c in t.columns} for t in metadata.sorted_tables}


ASSIGN = ("INSERT INTO yaml_demo.assignment VALUES "
          "('X{n}', '{task}', '{person}', '{status}', 'A001', NULL, 1)")


@pytest.mark.parametrize(
    ("statement", "constraint"),
    [
        (ASSIGN.format(n=1, task="T009", person="P008", status="PROPOSED"),
         "uq_assignment_active_task"),
        (ASSIGN.format(n=1, task="T404", person="P008", status="PROPOSED"), "task_id_fkey"),
        (ASSIGN.format(n=1, task="T001", person="P404", status="PROPOSED"), "person_id_fkey"),
        (ASSIGN.format(n=1, task="T001", person="P008", status="MAYBE"), "status_check"),
        ("UPDATE yaml_demo.task SET workload_minutes = 0 WHERE id = 'T001'",
         "workload_minutes_check"),
        ("UPDATE yaml_demo.task SET week = '2027-W99' WHERE id = 'T001'", "week_check"),
        ("UPDATE yaml_demo.person_skill SET level = 6", "level_check"),
        ("INSERT INTO yaml_demo.domain_lock VALUES ('other')", "domain_lock_id_check"),
    ],
)
def test_database_constraints_reject_bad_rows(engine, repository, statement, constraint):
    """制約そのものの試験。必ず失敗する文だけを送るので、業務データは変わらない。"""
    with pytest.raises(IntegrityError, match=constraint), engine.begin() as connection:
        connection.execute(text(statement))


def test_cancelled_history_does_not_block_a_new_assignment(engine, repository):
    """partial UNIQUE は有効配置だけが対象。確認後に rollback する。"""
    with engine.connect() as connection:
        for n, status in enumerate(("CANCELLED", "CANCELLED", "PROPOSED")):
            connection.execute(
                text(ASSIGN.format(n=n, task="T001", person="P008", status=status))
            )
        connection.rollback()


def test_unmigrated_schema_is_reported(engine):
    with pytest.raises(SchemaNotReadyError), PostgresRepository(engine, "no_such").transaction():
        pass
