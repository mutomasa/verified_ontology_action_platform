"""canonical snapshot: 正規化・hash・参照整合性。"""

import pytest
from pydantic import ValidationError

from backend.domain.entities import Person, Skill, Task, TaskDependency
from backend.domain.snapshot import (
    Snapshot,
    SnapshotIntegrityError,
    check_integrity,
    snapshot_hash,
)


def _skill(skill_id, parent=None):
    return Skill(id=skill_id, name=skill_id, parent_skill_id=parent)


def _task(task_id, **overrides):
    values = dict(
        id=task_id, case_id="C1", stage="RFQ", status="OPEN", week="2027-W01",
        workload_minutes=480, required_role="BUYER", priority=3,
    )
    return Task(**(values | overrides))


def test_hash_does_not_depend_on_input_order():
    a, b = _skill("A"), _skill("B")
    assert snapshot_hash(Snapshot(skills=[a, b])) == snapshot_hash(Snapshot(skills=[b, a]))


def test_hash_changes_when_a_value_changes():
    assert snapshot_hash(Snapshot(skills=[_skill("A")])) != snapshot_hash(
        Snapshot(skills=[_skill("A", "B")])
    )


def test_json_round_trip_uses_camel_case_and_keeps_hash():
    original = Snapshot(skills=[_skill("A", "B"), _skill("B")])
    dumped = original.model_dump(mode="json", by_alias=True)

    assert dumped["skills"][0]["parentSkillId"] == "B"
    assert snapshot_hash(Snapshot.model_validate(dumped)) == snapshot_hash(original)


@pytest.mark.parametrize("week", ["2027-1", "2027-W00", "2027-W54", "W01", ""])
def test_invalid_week_is_rejected(week):
    with pytest.raises(ValidationError):
        _task("T1", week=week)


@pytest.mark.parametrize(
    "override", [{"workload_minutes": -1}, {"workload_minutes": "480"}, {"status": "UNKNOWN"}]
)
def test_invalid_task_values_are_rejected(override):
    with pytest.raises(ValidationError):
        _task("T1", **override)


def test_unknown_attribute_is_rejected():
    with pytest.raises(ValidationError):
        Skill(id="A", name="A", age=30)


def test_integrity_detects_duplicate_key():
    with pytest.raises(SnapshotIntegrityError, match="重複"):
        check_integrity(Snapshot(skills=[_skill("A"), _skill("A", "A")]))


def test_integrity_detects_dangling_reference():
    person = Person(
        id="P1", name="X", department_id="D404", active=True, capacity_minutes_per_week=2400
    )
    with pytest.raises(SnapshotIntegrityError, match="D404"):
        check_integrity(Snapshot(persons=[person]))


def test_integrity_detects_skill_cycle():
    with pytest.raises(SnapshotIntegrityError, match="循環"):
        check_integrity(Snapshot(skills=[_skill("A", "B"), _skill("B", "A")]))


def test_integrity_detects_task_dependency_cycle(fixture_snapshot):
    small = fixture_snapshot("small")
    first, second = small.tasks[0].id, small.tasks[1].id
    cyclic = small.model_copy(update={"dependencies": (
        TaskDependency(task_id=first, predecessor_id=second),
        TaskDependency(task_id=second, predecessor_id=first),
    )})
    with pytest.raises(SnapshotIntegrityError, match="循環"):
        check_integrity(cyclic)
