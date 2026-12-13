"""ある時点の業務状態。ロック・監査・provenance は含めない。"""

from typing import Self

from pydantic import model_validator

from backend.domain.entities import (
    Actor, Assignment, ConflictOfInterest, Department, Entity, Person, PersonRole, PersonSkill,
    ProcurementCase, Role, Skill, SkillRequirement, Supplier, Task, TaskDependency,
)
from backend.hashing import canonical_hash

# 各コレクションの主キー（並べ替えと重複検査に使う）
KEYS: dict[str, tuple[str, ...]] = {
    "departments": ("id",),
    "roles": ("id",),
    "skills": ("id",),
    "persons": ("id",),
    "person_skills": ("person_id", "skill_id"),
    "person_roles": ("person_id", "role_id"),
    "suppliers": ("id",),
    "cases": ("id",),
    "tasks": ("id",),
    "requirements": ("task_id", "skill_id"),
    "dependencies": ("task_id", "predecessor_id"),
    "conflicts": ("person_id", "supplier_id"),
    "actors": ("id",),
    "assignments": ("id",),
}


def key_of(collection: str, entity: Entity) -> tuple[str, ...]:
    return tuple(getattr(entity, name) for name in KEYS[collection])


class Snapshot(Entity):
    departments: tuple[Department, ...] = ()
    roles: tuple[Role, ...] = ()
    skills: tuple[Skill, ...] = ()
    persons: tuple[Person, ...] = ()
    person_skills: tuple[PersonSkill, ...] = ()
    person_roles: tuple[PersonRole, ...] = ()
    suppliers: tuple[Supplier, ...] = ()
    cases: tuple[ProcurementCase, ...] = ()
    tasks: tuple[Task, ...] = ()
    requirements: tuple[SkillRequirement, ...] = ()
    dependencies: tuple[TaskDependency, ...] = ()
    conflicts: tuple[ConflictOfInterest, ...] = ()
    actors: tuple[Actor, ...] = ()
    assignments: tuple[Assignment, ...] = ()

    @model_validator(mode="after")
    def _sort_collections(self) -> Self:
        for name in KEYS:
            ordered = sorted(getattr(self, name), key=lambda entity: key_of(name, entity))
            object.__setattr__(self, name, tuple(ordered))
        return self

    def find(self, collection: str, entity_id: str) -> Entity | None:
        """単一主キー `id` を持つコレクションから1件引く。"""
        return next((e for e in getattr(self, collection) if e.id == entity_id), None)

    def with_assignments(self, created: tuple[Assignment, ...]) -> "Snapshot":
        values = {name: getattr(self, name) for name in KEYS}
        return Snapshot(**(values | {"assignments": (*self.assignments, *created)}))


def snapshot_hash(snapshot: Snapshot) -> str:
    return canonical_hash(snapshot.model_dump(mode="json", by_alias=True))
