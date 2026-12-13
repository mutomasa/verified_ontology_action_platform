"""SQLAlchemy Core のテーブル定義。DDL の正は migration で、一致はテストで確認する。

schema は付けず、schema_translate_map で構成ごとの schema に読み替える。
"""

from pydantic import BaseModel
from sqlalchemy import Column, MetaData, Table
from sqlalchemy.dialects.postgresql import JSONB

from backend.domain.entities import (
    Assignment, ConflictOfInterest, Department, Person, PersonRole, PersonSkill, ProcurementCase,
    Role, Skill, SkillRequirement, Supplier, Task, TaskDependency,
)

metadata = MetaData()


def _entity_table(name: str, entity: type[BaseModel]) -> Table:
    return Table(name, metadata, *(Column(field) for field in entity.model_fields))


# snapshot のコレクション → (テーブル, エンティティ)。外部キーを満たす挿入順に並べる。
ENTITY_TABLES: dict[str, tuple[Table, type[BaseModel]]] = {
    collection: (_entity_table(table, entity), entity)
    for collection, table, entity in (
        ("departments", "department", Department),
        ("roles", "role", Role),
        ("skills", "skill", Skill),
        ("persons", "person", Person),
        ("person_skills", "person_skill", PersonSkill),
        ("person_roles", "person_role", PersonRole),
        ("suppliers", "supplier", Supplier),
        ("cases", "procurement_case", ProcurementCase),
        ("tasks", "task", Task),
        ("requirements", "skill_requirement", SkillRequirement),
        ("dependencies", "task_dependency", TaskDependency),
        ("conflicts", "conflict_of_interest", ConflictOfInterest),
    )
}
# Actor.role_ids は別テーブルに正規化するため個別に扱う
actor = Table("actor", metadata, Column("id"), Column("person_id"))
actor_role = Table("actor_role", metadata, Column("actor_id"), Column("role_id"))
assignment = _entity_table("assignment", Assignment)

domain_lock = Table("domain_lock", metadata, Column("id"))
action_log = Table(
    "action_log", metadata,
    Column("id"), Column("request_id"), Column("pattern_id"), Column("action_type"),
    Column("actor_id"), Column("inputs", JSONB), Column("result"), Column("reasons", JSONB),
    Column("pre_state_hash"), Column("post_state_hash"), Column("spec_hash"),
    Column("created_at"),
)
ontology_artifact = Table(
    "ontology_artifact", metadata,
    Column("path"), Column("content"), Column("sha256"), Column("spec_hash"),
)
