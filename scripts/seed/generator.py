"""標準データセットの決定論的生成器。乱数は引数の seed だけに依存する。"""

from random import Random

from backend.domain.entities import (
    Assignment, ConflictOfInterest, Person, PersonRole, PersonSkill, ProcurementCase,
    SkillRequirement, Supplier, Task, TaskDependency,
)
from backend.domain.snapshot import Snapshot
from scripts.seed import catalog

CASE_IDS = tuple(f"C{number:03d}" for number in range(1, 13))
# 生成する人材: 番号範囲 → (ロール, 部署)。P028〜P030 は依頼部門で調達ロールを持たない。
GENERATED_GROUPS = (
    (range(8, 16), "BUYER", "D001"),
    (range(16, 19), "LEGAL", "D002"),
    (range(19, 23), "APPROVER", "D001"),
    (range(23, 26), "INSPECTOR", "D003"),
    (range(26, 28), "MANAGER", "D001"),
    (range(28, 31), None, "D004"),
)
# 上位スキルの代わりに下位スキルだけを持つ人（スキル継承のデモ）と、期限切れの人
SUBSTITUTED_SKILL = ("P011", "SOURCING", "GLOBAL_SOURCING")
EXPIRED_PERSON = "P015"
# 初期配置: 案件の REQUIREMENTS 工程 → (担当, 分, 状態)。P001〜P004 の既存負荷を作る。
INITIAL_ASSIGNMENTS = {
    "C001": ("P008", 360, "COMPLETED"),
    "C002": ("P001", 900, "CONFIRMED"),
    "C003": ("P001", 900, "CONFIRMED"),
    "C004": ("P002", 1110, "CONFIRMED"),
    "C005": ("P002", 1110, "CONFIRMED"),
    "C006": ("P003", 600, "CONFIRMED"),
    "C007": ("P004", 600, "CONFIRMED"),
    "C008": ("P009", 480, "CONFIRMED"),
    "C009": ("P010", 480, "PROPOSED"),
    "C010": ("P011", 480, "PROPOSED"),
}
CONFLICTS = (("P004", "S001", True), ("P012", "S005", True), ("P013", "S007", True),
             ("P017", "S002", True), ("P020", "S009", False))


def generate_seed(seed: int = 42) -> Snapshot:
    rng = Random(seed)
    persons, person_roles, person_skills = catalog.fixed_people()
    for generated in _generated_people(rng):
        persons.append(generated[0])
        person_roles += generated[1]
        person_skills += generated[2]
    tasks = [task for case_id in CASE_IDS for task in _case_tasks(rng, case_id)]
    return Snapshot(
        departments=catalog.departments(), roles=catalog.roles(), skills=catalog.skills(),
        persons=persons, person_roles=person_roles, person_skills=person_skills,
        suppliers=_suppliers(rng), cases=_cases(rng), tasks=tasks,
        requirements=_requirements(tasks), dependencies=_dependencies(tasks),
        conflicts=[ConflictOfInterest(person_id=p, supplier_id=s, active=a)
                   for p, s, a in CONFLICTS],
        actors=catalog.actors(), assignments=_assignments(),
    )


def _generated_people(rng: Random) -> list[tuple[Person, list[PersonRole], list[PersonSkill]]]:
    return [
        _person(rng, f"P{number:03d}", role, department)
        for numbers, role, department in GENERATED_GROUPS
        for number in numbers
    ]


def _person(rng: Random, person_id: str, role: str | None, department: str):
    person = Person(
        id=person_id, name=f"{(role or 'Requester').title()}-{person_id}",
        department_id=department, active=True,
        capacity_minutes_per_week=rng.choice((1800, 2100, 2400)),
    )
    roles = [PersonRole(person_id=person_id, role_id=role)] if role else []
    return person, roles, _person_skills(rng, person_id, role)


def _person_skills(rng: Random, person_id: str, role: str | None) -> list[PersonSkill]:
    until = catalog.PREVIOUS_WEEK if person_id == EXPIRED_PERSON else catalog.VALID_UNTIL
    return [
        PersonSkill(person_id=person_id, skill_id=_substitute(person_id, skill),
                    level=rng.randint(3, 5), valid_until_week=until)
        for skill in catalog.SKILLS_BY_ROLE.get(role, ())
    ]


def _substitute(person_id: str, skill: str) -> str:
    target_person, parent, child = SUBSTITUTED_SKILL
    return child if (person_id, skill) == (target_person, parent) else skill


def _suppliers(rng: Random) -> list[Supplier]:
    return [
        Supplier(id=f"S{n:03d}", name=f"Supplier-{n:02d}",
                 risk_level=rng.choice(("LOW", "MEDIUM", "HIGH")))
        for n in range(1, 13)
    ]


def _cases(rng: Random) -> list[ProcurementCase]:
    """C002 だけは承認者 P019 が依頼者（依頼者による承認の拒否を試すため）。"""
    return [
        ProcurementCase(
            id=case_id, category=rng.choice(("IT", "FACILITY", "LOGISTICS", "MATERIAL")),
            amount_jpy=rng.randint(1, 500) * 100_000, supplier_id=case_id.replace("C", "S"),
            status="IN_PROGRESS",
            requester_id="P019" if case_id == "C002" else rng.choice(("P028", "P029", "P030")),
        )
        for case_id in CASE_IDS
    ]


def task_id_for(case_id: str, stage_index: int) -> str:
    """工程順の通し番号。C001 だけは RFQ を T001 にするため先頭2件を入れ替える。"""
    number = (int(case_id[1:]) - 1) * len(catalog.STAGES) + stage_index + 1
    return f"T{ {1: 2, 2: 1}.get(number, number):03d}"


def _case_tasks(rng: Random, case_id: str) -> list[Task]:
    return [
        _task(rng, case_id, index, stage, role)
        for index, (stage, (_, role)) in enumerate(catalog.STAGES.items())
    ]


def _task(rng: Random, case_id: str, index: int, stage: str, role: str) -> Task:
    workload, priority = rng.choice((240, 360, 480, 600)), rng.randint(1, 5)
    week, status = catalog.WEEKS[index], "OPEN"
    if case_id == "C001":  # T001（RFQ）を W01 にし、その前工程を完了済みにする
        week = (catalog.PREVIOUS_WEEK, *catalog.WEEKS)[index]
        status = "DONE" if index == 0 else "OPEN"
        workload = 480 if index == 1 else workload
    if index == 0 and case_id in INITIAL_ASSIGNMENTS:
        workload = INITIAL_ASSIGNMENTS[case_id][1]
    return Task(id=task_id_for(case_id, index), case_id=case_id, stage=stage, status=status,
                week=week, workload_minutes=workload, required_role=role, priority=priority)


def _requirements(tasks: list[Task]) -> list[SkillRequirement]:
    return [
        SkillRequirement(task_id=task.id, skill_id=skill, min_level=3)
        for task in tasks
        for skill in catalog.STAGES[task.stage][0]
    ]


def _dependencies(tasks: list[Task]) -> list[TaskDependency]:
    """同一案件の直前の工程に依存する。tasks は工程順に並んでいる。"""
    return [
        TaskDependency(task_id=task.id, predecessor_id=previous.id)
        for previous, task in zip(tasks, tasks[1:])
        if previous.case_id == task.case_id
    ]


def _assignments() -> list[Assignment]:
    return [
        Assignment(
            id=f"ASG-SEED-{number:03d}", task_id=task_id_for(case_id, 0), person_id=person_id,
            status=status, created_by="A001",
            approved_by=None if status == "PROPOSED" else "A002", version=1,
        )
        for number, (case_id, (person_id, _, status)) in enumerate(INITIAL_ASSIGNMENTS.items(), 1)
    ]
