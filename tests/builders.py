"""テスト用の最小世界。P1 は T1 に配置可能で、各テストが1点だけ変えて境界を調べる。"""

from backend.domain.entities import (
    Actor, Assignment, Department, Person, PersonRole, PersonSkill, ProcurementCase, Role, Skill,
    SkillRequirement, Supplier, Task,
)
from backend.domain.snapshot import Snapshot

WEEK = "2027-W01"


def task(task_id: str, **overrides) -> Task:
    values = dict(
        id=task_id, case_id="C1", stage="RFQ", status="OPEN", week=WEEK,
        workload_minutes=480, required_role="BUYER", priority=3,
    )
    return Task(**(values | overrides))


def assignment(task_id: str, person_id: str = "P1", status: str = "CONFIRMED") -> Assignment:
    return Assignment(
        id=f"A-{task_id}", task_id=task_id, person_id=person_id, status=status,
        created_by="M1", approved_by=None, version=1,
    )


def case(case_id: str, **overrides) -> ProcurementCase:
    values = dict(
        id=case_id, category="IT", amount_jpy=1, supplier_id="S1", status="IN_PROGRESS",
        requester_id="P9",
    )
    return ProcurementCase(**(values | overrides))


def person(person_id: str, **overrides) -> Person:
    values = dict(
        id=person_id, name=person_id, department_id="D1", active=True,
        capacity_minutes_per_week=2400,
    )
    return Person(**(values | overrides))


def skill(skill_id: str, level: int = 4, until: str = "2027-W52", person_id: str = "P1"):
    return PersonSkill(
        person_id=person_id, skill_id=skill_id, level=level, valid_until_week=until
    )


def world(**overrides) -> Snapshot:
    values = dict(
        departments=[Department(id="D1", name="D1")],
        roles=[Role(id=r, name=r) for r in ("BUYER", "APPROVER", "INSPECTOR", "MANAGER")],
        skills=[
            Skill(id="SOURCING", name="SOURCING", parent_skill_id=None),
            Skill(id="RFQ", name="RFQ", parent_skill_id=None),
            Skill(id="GLOBAL_SOURCING", name="GLOBAL_SOURCING", parent_skill_id="SOURCING"),
        ],
        persons=[person("P1"), person("P9")],
        person_roles=[PersonRole(person_id="P1", role_id="BUYER")],
        person_skills=[skill("SOURCING"), skill("RFQ")],
        suppliers=[Supplier(id="S1", name="S1", risk_level="LOW")],
        cases=[case("C1"), case("C2")],
        tasks=[task("T1")],
        requirements=[
            SkillRequirement(task_id="T1", skill_id="SOURCING", min_level=3),
            SkillRequirement(task_id="T1", skill_id="RFQ", min_level=3),
        ],
        actors=[
            Actor(id="M1", person_id=None, role_ids=("MANAGER",)),
            Actor(id="B1", person_id="P1", role_ids=("BUYER",)),
        ],
    )
    return Snapshot(**(values | overrides))
