"""seed=42 の生成器: 決定論・件数・固定レコード・初期状態の全制約充足。"""

from pathlib import Path

import pytest

from backend.domain.actions import ActionCommand, evaluate_action
from backend.domain.load import weekly_load
from backend.domain.snapshot import Snapshot, check_integrity, snapshot_hash
from scripts.seed.consistency import check_skill_hierarchy
from scripts.seed.files import SEED_FILES, read_seed, write_seed
from scripts.seed.fixtures import FIXTURES
from scripts.seed.generator import generate_seed

ROOT = Path(__file__).resolve().parents[2]
LOADS = {"P001": 1800, "P002": 2220, "P003": 600, "P004": 600, "P005": 0, "P006": 0, "P007": 0}


def test_same_seed_gives_same_hash():
    assert snapshot_hash(generate_seed(42)) == snapshot_hash(generate_seed(42))


def test_different_seed_gives_different_hash():
    assert snapshot_hash(generate_seed(42)) != snapshot_hash(generate_seed(43))


def test_committed_files_match_the_generator(seed_snapshot):
    assert snapshot_hash(seed_snapshot) == snapshot_hash(generate_seed(42))


@pytest.mark.parametrize("name", FIXTURES)
def test_committed_fixtures_match_the_generator(fixture_snapshot, name):
    assert fixture_snapshot(name) == FIXTURES[name]()
    check_integrity(fixture_snapshot(name))


def test_files_are_byte_identical_when_regenerated(tmp_path):
    write_seed(generate_seed(42), tmp_path)
    for filename in SEED_FILES:
        assert (tmp_path / filename).read_bytes() == (ROOT / "data/seed" / filename).read_bytes()


def test_read_write_round_trip(tmp_path):
    write_seed(generate_seed(42), tmp_path)
    assert read_seed(tmp_path) == generate_seed(42)


def test_standard_counts(seed_snapshot):
    expected = dict(persons=30, departments=4, skills=16, roles=5, suppliers=12, cases=12,
                    tasks=96, assignments=10, conflicts=5)
    assert {name: len(getattr(seed_snapshot, name)) for name in expected} == expected


def test_seed_is_referentially_consistent(seed_snapshot, ontology):
    check_integrity(seed_snapshot)
    check_skill_hierarchy(seed_snapshot, ontology.policies)


def test_skill_hierarchy_mismatch_is_rejected(seed_snapshot, ontology):
    changed = seed_snapshot.skills[0].model_copy(update={"parent_skill_id": "RFQ"})
    broken = seed_snapshot.model_copy(update={"skills": (changed, *seed_snapshot.skills[1:])})
    with pytest.raises(ValueError, match=changed.id):
        check_skill_hierarchy(broken, ontology.policies)


@pytest.mark.parametrize(("person_id", "minutes"), LOADS.items())
def test_fixed_people_have_the_specified_load(seed_snapshot, ontology, person_id, minutes):
    counted = ontology.policies.capacity_counted_statuses
    assert weekly_load(seed_snapshot, person_id, "2027-W01", counted) == minutes
    assert seed_snapshot.find("persons", person_id).capacity_minutes_per_week == 2400


def test_t001_matches_the_specification(seed_snapshot):
    task = seed_snapshot.find("tasks", "T001")
    assert (task.case_id, task.stage, task.workload_minutes, task.week, task.status) == (
        "C001", "RFQ", 480, "2027-W01", "OPEN",
    )
    assert seed_snapshot.find("cases", "C001").supplier_id == "S001"
    required = {r.skill_id: r.min_level for r in seed_snapshot.requirements if r.task_id == "T001"}
    assert required == {"SOURCING": 3, "RFQ": 3}
    before = [d.predecessor_id for d in seed_snapshot.dependencies if d.task_id == "T001"]
    assert before and all(seed_snapshot.find("tasks", t).status == "DONE" for t in before)


def test_every_active_seed_assignment_satisfies_all_guards(seed_snapshot, ontology):
    """初期の有効配置を1件ずつ外し、同じ配置が改めて許可されることを確認する。"""
    active = [a for a in seed_snapshot.assignments if a.is_active]
    assert len(active) == 9
    for target in active:
        others = [a for a in seed_snapshot.assignments if a.id != target.id]
        values = {name: getattr(seed_snapshot, name) for name in Snapshot.model_fields}
        command = ActionCommand(
            request_id="CHECK", action_type="AssignPerson",
            parameters={"taskId": target.task_id, "personId": target.person_id},
        )
        decision = evaluate_action(
            ontology, Snapshot(**(values | {"assignments": others})),
            seed_snapshot.find("actors", "A001"), command,
        )
        assert decision.reason_codes == (), target.id
