"""登録済みガードを1つずつ境界値で確認する（R01〜R05, R08, D16）。"""

import pytest

from backend.domain.entities import ConflictOfInterest, PersonRole, TaskDependency
from backend.domain.guards import GUARDS, AssignmentContext, MissingFactError
from tests.builders import assignment, case, person, skill, task, world


@pytest.fixture
def run(ontology):
    def _run(guard_id, snapshot, task_id="T1", person_id="P1"):
        context = AssignmentContext(
            snapshot=snapshot, policies=ontology.policies,
            task=snapshot.find("tasks", task_id), person=snapshot.find("persons", person_id),
        )
        return tuple(str(code) for code in GUARDS[guard_id](context))

    return _run


def test_every_guard_accepts_the_baseline(run):
    assert {guard_id: run(guard_id, world()) for guard_id in GUARDS} == dict.fromkeys(GUARDS, ())


# --- PERSON_ACTIVE / ROLE_MATCH ---

def test_inactive_person(run):
    snapshot = world(persons=[person("P1", active=False)])
    assert run("PERSON_ACTIVE", snapshot) == ("PERSON_INACTIVE",)


def test_missing_role(run):
    snapshot = world(person_roles=[PersonRole(person_id="P1", role_id="APPROVER")])
    assert run("ROLE_MATCH", snapshot) == ("ROLE_MISMATCH",)


# --- SKILL_MATCH ---

@pytest.mark.parametrize(
    ("skills", "expected"),
    [
        ([skill("SOURCING", 3), skill("RFQ", 3)], ()),
        ([skill("SOURCING", 2), skill("RFQ", 3)], ("SKILL_INSUFFICIENT",)),
        ([skill("SOURCING", 3)], ("SKILL_INSUFFICIENT",)),
        # 期限はその週を含む
        ([skill("SOURCING", until="2027-W01"), skill("RFQ")], ()),
        ([skill("SOURCING", until="2026-W53"), skill("RFQ")], ("SKILL_EXPIRED",)),
        # 期限切れかつレベル不足は「不足」。更新しても満たせないため
        ([skill("SOURCING", 2, until="2026-W53"), skill("RFQ")], ("SKILL_INSUFFICIENT",)),
        ([skill("SOURCING", until="2026-W53"), skill("RFQ", 1)],
         ("SKILL_INSUFFICIENT", "SKILL_EXPIRED")),
        # 下位スキルは上位スキルの要件を満たす
        ([skill("GLOBAL_SOURCING", 3), skill("RFQ")], ()),
        ([skill("GLOBAL_SOURCING", 2), skill("RFQ")], ("SKILL_INSUFFICIENT",)),
    ],
)
def test_skill_match(run, skills, expected):
    assert run("SKILL_MATCH", world(person_skills=skills)) == expected


def test_parent_skill_does_not_satisfy_child_requirement(run):
    requirement = world().requirements[1].model_copy(update={"skill_id": "GLOBAL_SOURCING"})
    assert run("SKILL_MATCH", world(requirements=[requirement])) == ("SKILL_INSUFFICIENT",)


def test_unknown_requirements_are_a_missing_fact(run):
    with pytest.raises(MissingFactError):
        run("SKILL_MATCH", world(requirements=[]))


# --- CAPACITY_OK ---

@pytest.mark.parametrize(
    ("load", "expected"), [(1800, ()), (1920, ()), (1921, ("CAPACITY_EXCEEDED",)),
                           (2220, ("CAPACITY_EXCEEDED",))],
)
def test_capacity_boundary(run, load, expected):
    snapshot = world(
        tasks=[task("T1"), task("T2", case_id="C2", workload_minutes=load)],
        assignments=[assignment("T2")],
    )
    assert run("CAPACITY_OK", snapshot) == expected


@pytest.mark.parametrize(
    ("status", "expected"),
    [("PROPOSED", ("CAPACITY_EXCEEDED",)), ("CONFIRMED", ("CAPACITY_EXCEEDED",)),
     ("COMPLETED", ("CAPACITY_EXCEEDED",)), ("CANCELLED", ())],
)
def test_capacity_counts_by_assignment_status(run, status, expected):
    snapshot = world(
        tasks=[task("T1"), task("T2", workload_minutes=2400)],
        assignments=[assignment("T2", status=status)],
    )
    assert run("CAPACITY_OK", snapshot) == expected


def test_capacity_ignores_other_weeks_and_other_people(run):
    snapshot = world(
        tasks=[task("T1"), task("T2", week="2027-W02", workload_minutes=2400),
               task("T3", workload_minutes=2400)],
        assignments=[assignment("T2"), assignment("T3", person_id="P9")],
    )
    assert run("CAPACITY_OK", snapshot) == ()


# --- NO_COI ---

@pytest.mark.parametrize(
    ("supplier", "active", "expected"),
    [("S1", True, ("CONFLICT_OF_INTEREST",)), ("S1", False, ()), ("S2", True, ())],
)
def test_conflict_of_interest(run, supplier, active, expected):
    conflict = ConflictOfInterest(person_id="P1", supplier_id=supplier, active=active)
    assert run("NO_COI", world(conflicts=[conflict])) == expected


def test_unknown_case_is_a_missing_fact(run):
    with pytest.raises(MissingFactError):
        run("NO_COI", world(cases=[]))


# --- NO_SOD_CONFLICT ---

@pytest.mark.parametrize(
    ("existing_role", "new_role", "expected"),
    [
        ("BUYER", "APPROVER", ("SOD_CONFLICT",)),
        ("APPROVER", "BUYER", ("SOD_CONFLICT",)),
        ("BUYER", "INSPECTOR", ("SOD_CONFLICT",)),
        ("BUYER", "BUYER", ()),
        ("APPROVER", "INSPECTOR", ()),
    ],
)
def test_sod_role_pairs(run, existing_role, new_role, expected):
    snapshot = world(
        tasks=[task("T1", required_role=new_role), task("T2", required_role=existing_role)],
        assignments=[assignment("T2")],
    )
    assert run("NO_SOD_CONFLICT", snapshot) == expected


@pytest.mark.parametrize(
    ("status", "expected"), [("COMPLETED", ("SOD_CONFLICT",)), ("CANCELLED", ())]
)
def test_sod_counts_completed_but_not_cancelled(run, status, expected):
    snapshot = world(
        tasks=[task("T1", required_role="APPROVER"), task("T2")],
        assignments=[assignment("T2", status=status)],
    )
    assert run("NO_SOD_CONFLICT", snapshot) == expected


def test_sod_is_scoped_to_one_case(run):
    snapshot = world(
        tasks=[task("T1", required_role="APPROVER"), task("T2", case_id="C2")],
        assignments=[assignment("T2")],
    )
    assert run("NO_SOD_CONFLICT", snapshot) == ()


@pytest.mark.parametrize(("role", "expected"), [("APPROVER", ("SOD_CONFLICT",)), ("BUYER", ())])
def test_requester_cannot_approve_own_case(run, role, expected):
    snapshot = world(
        cases=[case("C1", requester_id="P1")], tasks=[task("T1", required_role=role)]
    )
    assert run("NO_SOD_CONFLICT", snapshot) == expected


# --- TASK_ASSIGNABLE ---

@pytest.mark.parametrize(
    ("status", "expected"),
    [("PROPOSED", ("TASK_ALREADY_ASSIGNED",)), ("CONFIRMED", ("TASK_ALREADY_ASSIGNED",)),
     ("CANCELLED", ())],
)
def test_task_with_existing_assignment(run, status, expected):
    snapshot = world(assignments=[assignment("T1", person_id="P9", status=status)])
    assert run("TASK_ASSIGNABLE", snapshot) == expected


@pytest.mark.parametrize("status", ["IN_PROGRESS", "DONE"])
def test_started_task_is_not_assignable(run, status):
    assert run("TASK_ASSIGNABLE", world(tasks=[task("T1", status=status)])) == (
        "TASK_NOT_ASSIGNABLE",
    )


# --- DEPENDENCIES_DONE ---

@pytest.mark.parametrize(
    ("status", "expected"),
    [("DONE", ()), ("OPEN", ("DEPENDENCY_NOT_DONE",)), ("IN_PROGRESS", ("DEPENDENCY_NOT_DONE",))],
)
def test_dependencies(run, status, expected):
    snapshot = world(
        tasks=[task("T1"), task("T0", status=status)],
        dependencies=[TaskDependency(task_id="T1", predecessor_id="T0")],
    )
    assert run("DEPENDENCIES_DONE", snapshot) == expected
