"""小規模 fixture（検証器用）と境界条件 fixture。値は固定で乱数を使わない。"""

from collections.abc import Callable

from backend.domain.entities import (
    Actor, Assignment, Person, PersonRole, PersonSkill, ProcurementCase, SkillRequirement,
    Supplier, Task, TaskDependency,
)
from backend.domain.snapshot import Snapshot
from scripts.seed import catalog

THIS_WEEK, NEXT_WEEK = catalog.WEEKS[:2]


def _person(person_id: str) -> Person:
    return Person(id=person_id, name=person_id, department_id="D001", active=True,
                  capacity_minutes_per_week=2400)


def _skills(person_id: str, *skill_ids: str, until: str = catalog.VALID_UNTIL):
    return [PersonSkill(person_id=person_id, skill_id=s, level=4, valid_until_week=until)
            for s in skill_ids]


def _roles(**roles_by_person: tuple[str, ...]) -> list[PersonRole]:
    return [PersonRole(person_id=p, role_id=r)
            for p, role_ids in roles_by_person.items() for r in role_ids]


def _case(case_id: str) -> ProcurementCase:
    return ProcurementCase(id=case_id, category="IT", amount_jpy=1_000_000, supplier_id="S001",
                           status="IN_PROGRESS", requester_id="REQ")


def _task(task_id: str, case_id: str, stage: str, **overrides) -> Task:
    values = dict(id=task_id, case_id=case_id, stage=stage, status="OPEN", week=THIS_WEEK,
                  workload_minutes=480, required_role=catalog.STAGES[stage][1], priority=3)
    return Task(**(values | overrides))


def _assignment(task_id: str, person_id: str, status: str = "CONFIRMED") -> Assignment:
    return Assignment(id=f"ASG-{task_id}", task_id=task_id, person_id=person_id, status=status,
                      created_by="A001", approved_by="A002", version=1)


def _snapshot(tasks: list[Task], **values) -> Snapshot:
    requirements = [SkillRequirement(task_id=t.id, skill_id=s, min_level=3)
                    for t in tasks for s in catalog.STAGES[t.stage][0]]
    return Snapshot(
        departments=catalog.departments(), roles=catalog.roles(), skills=catalog.skills(),
        suppliers=[Supplier(id="S001", name="Supplier-01", risk_level="LOW")],
        actors=[Actor(id=a, person_id=None, role_ids=("MANAGER",)) for a in ("A001", "A002")],
        tasks=tasks, requirements=requirements, **values,
    )


def small() -> Snapshot:
    """配置候補3人（+依頼者1人）・2案件・4タスク・1週。空の配置から始まる。"""
    return _snapshot(
        tasks=[_task("T1", "C1", "RFQ"), _task("T2", "C1", "APPROVAL"),
               _task("T3", "C2", "RFQ"), _task("T4", "C2", "INSPECTION")],
        persons=[_person(p) for p in ("P1", "P2", "P3", "REQ")],
        person_roles=_roles(P1=("BUYER",), P2=("BUYER", "APPROVER"), P3=("INSPECTOR",)),
        person_skills=[*_skills("P1", "SOURCING", "RFQ"),
                       *_skills("P2", "SOURCING", "RFQ", "APPROVAL"), *_skills("P3", "INSPECTION")],
        cases=[_case("C1"), _case("C2")],
        dependencies=[TaskDependency(task_id="T2", predecessor_id="T1"),
                      TaskDependency(task_id="T4", predecessor_id="T3")],
    )


# 境界条件 fixture の候補者: ID → (スキル期限, 既存負荷の週, 既存負荷の分)
BOUNDARY_PEOPLE = {
    "X-AT-LIMIT": (catalog.VALID_UNTIL, THIS_WEEK, 1920),
    "X-OVER-LIMIT": (catalog.VALID_UNTIL, THIS_WEEK, 1921),
    "X-LAST-VALID-WEEK": (THIS_WEEK, None, 0),
    "X-EXPIRED": (catalog.PREVIOUS_WEEK, None, 0),
    "X-BUSY-NEXT-WEEK": (catalog.VALID_UNTIL, NEXT_WEEK, 2400),
}


def boundary() -> Snapshot:
    """容量ちょうど/1分超過、期限最終週/期限切れ、週またぎ、依存未完了、職務分離（D06, D16）。"""
    loads = {p: (week, minutes) for p, (_, week, minutes) in BOUNDARY_PEOPLE.items() if week}
    load_tasks = [_task(f"LOAD-{p}", "C-LOAD", "RFQ", week=week, workload_minutes=minutes)
                  for p, (week, minutes) in loads.items()]
    people = (*BOUNDARY_PEOPLE, "P006")
    return _snapshot(
        tasks=[*load_tasks, _task("X-RFQ", "C-X", "RFQ"),
               _task("X-RFQ-NEXT-WEEK", "C-X", "RFQ", week=NEXT_WEEK),
               _task("X-BLOCKED", "C-X", "RFQ"), _task("X-UNFINISHED", "C-X", "REQUIREMENTS"),
               _task("X-DONE-RFQ", "C-SOD", "RFQ", status="DONE"),
               _task("X-APPROVAL", "C-SOD", "APPROVAL")],
        persons=[_person(p) for p in (*people, "REQ")],
        person_roles=[*(PersonRole(person_id=p, role_id="BUYER") for p in people),
                      PersonRole(person_id="P006", role_id="APPROVER")],
        person_skills=[
            *(s for p, (until, _, _) in BOUNDARY_PEOPLE.items()
              for s in _skills(p, "SOURCING", "RFQ", until=until)),
            *_skills("P006", "SOURCING", "RFQ", "APPROVAL"),
        ],
        cases=[_case("C-X"), _case("C-LOAD"), _case("C-SOD")],
        dependencies=[TaskDependency(task_id="X-BLOCKED", predecessor_id="X-UNFINISHED"),
                      TaskDependency(task_id="X-APPROVAL", predecessor_id="X-DONE-RFQ")],
        assignments=[*(_assignment(f"LOAD-{p}", p) for p in loads),
                     _assignment("X-DONE-RFQ", "P006", "COMPLETED")],
    )


FIXTURES: dict[str, Callable[[], Snapshot]] = {"small": small, "boundary": boundary}
