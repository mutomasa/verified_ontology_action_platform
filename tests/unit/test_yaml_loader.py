"""YAML 原本 → IR。原本を一時ディレクトリに複製し、1箇所だけ壊して拒否を確認する。"""

import shutil
from pathlib import Path

import pytest

from backend.ontology.ir import OntologyError, spec_hash
from backend.ontology.yaml_loader import load_yaml_ontology

SOURCE = Path(__file__).resolve().parents[2] / "ontology" / "yaml"


@pytest.fixture
def edited(tmp_path):
    """(ファイル名, 置換前, 置換後) を適用した原本を読み込む関数。"""

    def load(filename: str, old: str, new: str):
        target = tmp_path / "yaml"
        shutil.copytree(SOURCE, target, dirs_exist_ok=True)
        path = target / filename
        text = path.read_text(encoding="utf-8")
        assert old in text, f"置換対象がありません: {old}"
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return load_yaml_ontology(target)

    return load


def test_loads_assign_person_contract(ontology):
    action = ontology.actions["AssignPerson"]

    assert action.target == "Task"
    assert action.authorized_roles == ("MANAGER",)
    assert set(action.guards) == {
        "PERSON_ACTIVE", "ROLE_MATCH", "SKILL_MATCH", "CAPACITY_OK",
        "NO_COI", "NO_SOD_CONFLICT", "TASK_ASSIGNABLE", "DEPENDENCIES_DONE",
    }
    assert action.effects == ("CREATE_PROPOSED_ASSIGNMENT", "APPEND_AUDIT")


def test_link_has_direction_and_cardinality(ontology):
    link = ontology.links["HAS_SKILL"]
    assert (link.from_, link.to, link.cardinality) == ("Person", "Skill", "many_to_many")


def test_provenance_records_every_source_file(ontology):
    assert {Path(source.path).name for source in ontology.provenance} == {
        "objects.yaml", "links.yaml", "actions.yaml", "policies.yaml",
    }


def test_skill_hierarchy_is_transitively_closed(edited):
    ir = edited("policies.yaml", "skillHierarchy:", "skillHierarchy:\n    SUB_GLOBAL: GLOBAL_SOURCING")
    assert ir.policies.skill_hierarchy["SUB_GLOBAL"] == ("GLOBAL_SOURCING", "SOURCING")


def test_comment_only_change_keeps_spec_hash_but_changes_provenance(edited, ontology):
    ir = edited("actions.yaml", "actions:", "# コメント追加\nactions:")

    assert spec_hash(ir) == spec_hash(ontology)
    assert ir.provenance != ontology.provenance


def test_guard_removal_changes_spec_hash(edited, ontology):
    assert spec_hash(edited("actions.yaml", "      - CAPACITY_OK\n", "")) != spec_hash(ontology)


@pytest.mark.parametrize(
    ("filename", "old", "new", "message"),
    [
        ("objects.yaml", 'schemaVersion: "1.0"', "", "schemaVersion"),
        ("objects.yaml", 'schemaVersion: "1.0"', 'schemaVersion: "9.9"', "schemaVersion"),
        ("actions.yaml", "    target: Task\n", "    target: Task\n    target: Person\n", "重複キー"),
        ("links.yaml", "cardinality: many_to_many", "cardinality: several", "cardinality"),
        ("links.yaml", "to: Skill", "to: Skil", "Skil"),
        ("actions.yaml", "    target: Task\n", "    target: Tusk\n", "Tusk"),
        ("actions.yaml", "objectType: Person", "objectType: Parson", "Parson"),
        ("actions.yaml", "CAPACITY_OK", "CAPACITY_OKAY", "CAPACITY_OKAY"),
        ("actions.yaml", "CREATE_PROPOSED_ASSIGNMENT", "DROP_TABLE", "DROP_TABLE"),
        ("actions.yaml", "      - APPEND_AUDIT\n", "", "APPEND_AUDIT"),
        ("actions.yaml", "[MANAGER]", "[BOSS]", "BOSS"),
        ("actions.yaml", "      personId: {", "      humanId: {", "personId"),
        ("actions.yaml", "    target: Task\n", "    target: Task\n    python: os.system('x')\n", "python"),
        ("policies.yaml", "[BUYER, APPROVER]", "[BUYER, NOBODY]", "NOBODY"),
        ("policies.yaml", "GLOBAL_SOURCING: SOURCING", "SOURCING: GLOBAL_SOURCING\n    GLOBAL_SOURCING: SOURCING", "循環"),
        ("objects.yaml", "    key: id", "    key: identifier", "identifier"),
        ("objects.yaml", "{type: boolean, required: true}", "{type: boolean}", "required"),
        ("objects.yaml", "{type: boolean, required: true}", "{type: bool, required: true}", "type"),
    ],
)
def test_broken_source_is_rejected(edited, filename, old, new, message):
    with pytest.raises(OntologyError, match=message):
        edited(filename, old, new)


def test_unsafe_yaml_tag_is_rejected(edited):
    with pytest.raises(OntologyError):
        edited("actions.yaml", "    target: Task", "    target: !!python/name:os.system")


def test_missing_source_file_is_rejected(tmp_path):
    with pytest.raises(OntologyError, match="objects.yaml"):
        load_yaml_ontology(tmp_path)
