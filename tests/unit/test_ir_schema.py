"""IR の JSON Schema と、IR・エンティティの対応。"""

import json
from pathlib import Path

import pytest

from backend.domain import entities
from backend.ontology.ir import OntologyError, OntologyIR, parse_ir, spec_hash

SCHEMA = Path(__file__).resolve().parents[2] / "ontology" / "ir.schema.json"


def test_committed_json_schema_matches_the_model():
    assert json.loads(SCHEMA.read_text(encoding="utf-8")) == OntologyIR.model_json_schema()


def test_ir_round_trips_through_json(ontology):
    dumped = ontology.model_dump(mode="json", by_alias=True)
    assert spec_hash(parse_ir(dumped)) == spec_hash(ontology)


def test_guard_order_does_not_affect_spec_hash(ontology):
    dumped = ontology.model_dump(mode="json", by_alias=True)
    dumped["actions"]["AssignPerson"]["guards"].reverse()
    assert spec_hash(parse_ir(dumped)) == spec_hash(ontology)


@pytest.mark.parametrize("section", ["objects", "links", "actions", "policies"])
def test_missing_section_is_rejected(ontology, section):
    dumped = ontology.model_dump(mode="json", by_alias=True)
    del dumped[section]
    with pytest.raises(OntologyError, match=section):
        parse_ir(dumped)


@pytest.mark.parametrize(
    "object_type",
    ["Person", "Skill", "Role", "Department", "Supplier", "ProcurementCase", "Task",
     "Assignment", "Actor"],
)
def test_ir_properties_match_the_python_entity(ontology, object_type):
    """IR と実装の属性がずれたら検出する（必須/任意も比較）。"""
    fields = getattr(entities, object_type).model_fields
    implemented = {
        field.alias: type(None) not in getattr(field.annotation, "__args__", ())
        for field in fields.values()
    }
    declared = {
        name: prop.required for name, prop in ontology.objects[object_type].properties.items()
    }
    assert declared == implemented
