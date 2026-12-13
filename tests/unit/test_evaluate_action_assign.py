"""純粋関数 evaluate_action の AssignPerson（D01〜D07, D16）。DB は使わない。"""

import pytest

from backend.domain.actions import ActionCommand, evaluate_action, find_invariant_violations
from backend.domain.load import weekly_load
from backend.domain.snapshot import snapshot_hash
from tests.builders import assignment, task, world


@pytest.fixture
def assign(ontology):
    def _assign(snapshot, person_id, task_id="T001", actor_id="A001", **command):
        values = dict(
            request_id="REQ-1", action_type="AssignPerson",
            parameters={"taskId": task_id, "personId": person_id},
        )
        actor = snapshot.find("actors", actor_id)
        return evaluate_action(ontology, snapshot, actor, ActionCommand(**(values | command)))

    return _assign


def test_d01_eligible_buyer_is_allowed(assign, seed_snapshot, ontology):
    decision = assign(seed_snapshot, "P001")

    assert (decision.allowed, decision.reason_codes) == (True, ())
    created = decision.post_snapshot.find("assignments", "ASG-REQ-1")
    assert (created.task_id, created.person_id, created.status) == ("T001", "P001", "PROPOSED")
    assert (created.created_by, created.approved_by, created.version) == ("A001", None, 1)
    counted = ontology.policies.capacity_counted_statuses
    assert weekly_load(seed_snapshot, "P001", "2027-W01", counted) == 1800
    assert weekly_load(decision.post_snapshot, "P001", "2027-W01", counted) == 2280


@pytest.mark.parametrize(
    ("person_id", "reason"),
    [
        pytest.param("P002", "CAPACITY_EXCEEDED", id="D02"),
        pytest.param("P003", "SKILL_INSUFFICIENT", id="D03"),
        pytest.param("P004", "CONFLICT_OF_INTEREST", id="D04"),
        pytest.param("P007", "PERSON_INACTIVE", id="D05"),
    ],
)
def test_d02_to_d05_are_rejected_for_exactly_one_reason(assign, seed_snapshot, person_id, reason):
    decision = assign(seed_snapshot, person_id)

    assert (decision.allowed, decision.reason_codes) == (False, (reason,))
    assert snapshot_hash(decision.post_snapshot) == snapshot_hash(seed_snapshot)


def test_d06_dual_role_person_cannot_buy_and_approve_the_same_case(assign, fixture_snapshot):
    decision = assign(fixture_snapshot("boundary"), "P006", task_id="X-APPROVAL")
    assert decision.reason_codes == ("SOD_CONFLICT",)


def test_d07_second_assignment_is_rejected(assign, seed_snapshot):
    after_first = assign(seed_snapshot, "P001").post_snapshot
    decision = assign(after_first, "P006", request_id="REQ-2")
    assert decision.reason_codes == ("TASK_ALREADY_ASSIGNED",)


@pytest.mark.parametrize(
    ("person_id", "task_id", "reasons"),
    [
        ("X-AT-LIMIT", "X-RFQ", ()),
        ("X-OVER-LIMIT", "X-RFQ", ("CAPACITY_EXCEEDED",)),
        ("X-LAST-VALID-WEEK", "X-RFQ", ()),
        ("X-EXPIRED", "X-RFQ", ("SKILL_EXPIRED",)),
        ("X-BUSY-NEXT-WEEK", "X-RFQ", ()),
        ("X-BUSY-NEXT-WEEK", "X-RFQ-NEXT-WEEK", ("CAPACITY_EXCEEDED",)),
        ("X-AT-LIMIT", "X-BLOCKED", ("DEPENDENCY_NOT_DONE",)),
    ],
)
def test_d16_boundary_fixture(assign, fixture_snapshot, person_id, task_id, reasons):
    assert assign(fixture_snapshot("boundary"), person_id, task_id).reason_codes == reasons


def test_all_reasons_are_returned_in_fixed_order(assign, seed_snapshot):
    """P005 はロール・スキル違い、T003 は依存未完了。"""
    assert assign(seed_snapshot, "P005", task_id="T003").reason_codes == (
        "ROLE_MISMATCH", "SKILL_INSUFFICIENT", "DEPENDENCY_NOT_DONE",
    )


def test_guard_results_are_reported_per_guard(assign, seed_snapshot, ontology):
    results = assign(seed_snapshot, "P002").guard_results
    assert set(results) == set(ontology.actions["AssignPerson"].guards)
    assert {guard for guard, codes in results.items() if codes} == {"CAPACITY_OK"}


@pytest.mark.parametrize("actor_id", ["A003", "A004"])
def test_non_manager_is_not_authorized(assign, seed_snapshot, actor_id):
    assert assign(seed_snapshot, "P001", actor_id=actor_id).reason_codes == (
        "ACTION_NOT_AUTHORIZED",
    )


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"action_type": "DropEverything"}, "UNKNOWN_ACTION"),
        ({"parameters": {"taskId": "T001"}}, "INVALID_PARAMETERS"),
        ({"parameters": {"taskId": "T001", "personId": "P001", "actorId": "A001"}},
         "INVALID_PARAMETERS"),
        ({"parameters": {"taskId": "T404", "personId": "P001"}}, "OBJECT_NOT_FOUND"),
        ({"parameters": {"taskId": "T001", "personId": "P404"}}, "OBJECT_NOT_FOUND"),
    ],
)
def test_malformed_commands_fail_closed(assign, seed_snapshot, override, reason):
    decision = assign(seed_snapshot, "P001", **override)
    assert (decision.allowed, decision.reason_codes) == (False, (reason,))


def test_missing_facts_fail_closed(assign):
    decision = assign(world(requirements=[]), "P1", task_id="T1", actor_id="M1")
    assert decision.reason_codes == ("INSUFFICIENT_INFORMATION",)


@pytest.mark.parametrize("field", ["guards", "effects"])
def test_unregistered_rule_fails_closed(ontology, field):
    action = ontology.actions["AssignPerson"].model_copy(update={field: ("NOT_REGISTERED",)})
    broken = ontology.model_copy(update={"actions": {"AssignPerson": action}})
    snapshot = world()
    command = ActionCommand(
        request_id="R", action_type="AssignPerson", parameters={"taskId": "T1", "personId": "P1"}
    )
    decision = evaluate_action(broken, snapshot, snapshot.find("actors", "M1"), command)
    assert (decision.allowed, decision.reason_codes) == (False, ("UNKNOWN_RULE",))


def test_evaluation_is_pure(assign, seed_snapshot):
    before = snapshot_hash(seed_snapshot)
    assert assign(seed_snapshot, "P001") == assign(seed_snapshot, "P001")
    assert snapshot_hash(seed_snapshot) == before


def test_invariants_hold_after_an_allowed_action(assign, seed_snapshot, ontology):
    assert find_invariant_violations(ontology.policies, seed_snapshot) == ()
    assert find_invariant_violations(
        ontology.policies, assign(seed_snapshot, "P001").post_snapshot
    ) == ()


def test_invariant_check_detects_overload_and_double_assignment(ontology):
    overload = world(tasks=[task("T1", workload_minutes=2401)], assignments=[assignment("T1")])
    double = world(assignments=[
        assignment("T1"), assignment("T1", person_id="P9").model_copy(update={"id": "A-2"}),
    ])
    assert "R01" in find_invariant_violations(ontology.policies, overload)[0]
    assert "R03" in find_invariant_violations(ontology.policies, double)[0]
