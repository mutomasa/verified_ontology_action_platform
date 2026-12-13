"""独自 YAML 原本 → Canonical Ontology IR。"""

from pathlib import Path

from backend.domain.effects import EFFECT_CATALOG
from backend.domain.graph import find_cycle
from backend.domain.guards import GUARD_CATALOG
from backend.ontology.ir import (
    OntologyError, OntologyIR, Policies, SourceRef, parse_model, validate_ir,
)
from backend.ontology.yaml_loader.documents import (
    ActionsDocument, LinksDocument, ObjectsDocument, PoliciesDocument, PolicySection,
)
from backend.ontology.yaml_loader.reader import SourceFile, read_source

SOURCE_NAMES = ("objects.yaml", "links.yaml", "actions.yaml", "policies.yaml")


def read_yaml_sources(directory: Path) -> tuple[SourceFile, ...]:
    return tuple(read_source(directory, name) for name in SOURCE_NAMES)


def load_yaml_ontology(directory: Path) -> OntologyIR:
    return compile_yaml_ontology(read_yaml_sources(directory))


def compile_yaml_ontology(sources: tuple[SourceFile, ...]) -> OntologyIR:
    objects, links, actions, policies = sources
    ir = OntologyIR(
        ir_version="1.0",
        objects=parse_model(ObjectsDocument, objects.parse(), objects.name).objects,
        links=parse_model(LinksDocument, links.parse(), links.name).links,
        actions=parse_model(ActionsDocument, actions.parse(), actions.name).actions,
        policies=_policies(
            parse_model(PoliciesDocument, policies.parse(), policies.name).policies
        ),
        provenance=tuple(SourceRef(path=s.name, sha256=s.sha256) for s in sources),
    )
    validate_ir(ir, GUARD_CATALOG, EFFECT_CATALOG)
    return ir


def _policies(section: PolicySection) -> Policies:
    return Policies(
        skill_hierarchy=_transitive_closure(section.skill_hierarchy),
        capacity_counted_statuses=section.capacity.counted_statuses,
        sod_counted_statuses=section.segregation_of_duties.counted_statuses,
        sod_conflicting_roles=section.segregation_of_duties.conflicting_roles,
        requester_conflicting_roles=section.segregation_of_duties.requester_conflicting_roles,
    )


def _transitive_closure(parents: dict[str, str]) -> dict[str, tuple[str, ...]]:
    """YAML には推論器がないため、上位スキルの継承を明示ルールで展開する。"""
    cycle = find_cycle({child: [parent] for child, parent in parents.items()})
    if cycle:
        raise OntologyError(f"スキル階層の循環: {' -> '.join(cycle)}")
    return {child: tuple(_ancestors(child, parents)) for child in parents}


def _ancestors(skill: str, parents: dict[str, str]):
    while skill in parents:
        skill = parents[skill]
        yield skill
