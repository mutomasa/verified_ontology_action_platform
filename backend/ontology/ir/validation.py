"""IR の構造検証・参照検証・spec hash。問題があれば起動を拒否する。"""

from collections.abc import Iterator, Mapping
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from backend.hashing import canonical_hash
from backend.ontology.ir.models import ActionType, OntologyIR

MANDATORY_EFFECT = "APPEND_AUDIT"
# ルール ID → そのルールが必要とする Action パラメータ（名前 → Object Type）
RuleCatalog = Mapping[str, Mapping[str, str]]
Model = TypeVar("Model", bound=BaseModel)


class OntologyError(ValueError):
    """オントロジー定義が不正で、実行に使えない。"""


def parse_model(model: type[Model], data: object, source: str) -> Model:
    try:
        return model.model_validate(data)
    except ValidationError as error:
        details = "; ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()
        )
        raise OntologyError(f"{source}: {details}") from error


def parse_ir(data: object) -> OntologyIR:
    return parse_model(OntologyIR, data, "IR")


def spec_hash(ir: OntologyIR) -> str:
    return canonical_hash(ir.model_dump(mode="json", by_alias=True, exclude={"provenance"}))


def validate_ir(ir: OntologyIR, guards: RuleCatalog, effects: RuleCatalog) -> None:
    problems = [
        *_object_problems(ir),
        *_link_problems(ir),
        *_policy_problems(ir),
        *(p for name, action in ir.actions.items()
          for p in _action_problems(ir, name, action, guards, effects)),
    ]
    if problems:
        raise OntologyError("; ".join(problems))


def _enum_values(ir: OntologyIR, object_type: str, name: str) -> set[str]:
    definition = ir.objects.get(object_type)
    prop = definition.properties.get(name) if definition else None
    return set(prop.values) if prop else set()


def _object_problems(ir: OntologyIR) -> Iterator[str]:
    for name, definition in ir.objects.items():
        key = definition.properties.get(definition.key)
        if key is None or not key.required:
            yield f"{name}: key '{definition.key}' が必須属性として定義されていない"


def _link_problems(ir: OntologyIR) -> Iterator[str]:
    for name, link in ir.links.items():
        for endpoint in (link.from_, link.to):
            if endpoint not in ir.objects:
                yield f"{name}: 未定義の Object Type '{endpoint}'"


def _policy_problems(ir: OntologyIR) -> Iterator[str]:
    policies = ir.policies
    roles = {role for pair in policies.sod_conflicting_roles for role in pair}
    roles |= set(policies.requester_conflicting_roles)
    for role in sorted(roles - _enum_values(ir, "Role", "id")):
        yield f"policies: 未定義のロール '{role}'"
    statuses = {*policies.capacity_counted_statuses, *policies.sod_counted_statuses}
    for status in sorted(statuses - _enum_values(ir, "Assignment", "status")):
        yield f"policies: 未定義の Assignment status '{status}'"
    for skill, ancestors in policies.skill_hierarchy.items():
        if skill in ancestors:
            yield f"policies: スキル階層の循環 '{skill}'"


def _action_problems(
    ir: OntologyIR, name: str, action: ActionType, guards: RuleCatalog, effects: RuleCatalog
) -> Iterator[str]:
    referenced = {action.target, *(p.object_type for p in action.parameters.values())}
    for object_type in sorted(referenced - set(ir.objects)):
        yield f"{name}: 未定義の Object Type '{object_type}'"
    for role in sorted(set(action.authorized_roles) - _enum_values(ir, "Role", "id")):
        yield f"{name}: 未定義のロール '{role}'"
    if not action.authorized_roles or not action.guards:
        yield f"{name}: authorizedRoles と guards は1件以上必要"
    if MANDATORY_EFFECT not in action.effects:
        yield f"{name}: 必須の effect '{MANDATORY_EFFECT}' がない"
    yield from _rule_problems(name, action, "guard", action.guards, guards)
    yield from _rule_problems(name, action, "effect", action.effects, effects)


def _rule_problems(
    name: str, action: ActionType, kind: str, used: tuple[str, ...], catalog: RuleCatalog
) -> Iterator[str]:
    declared = {key: p.object_type for key, p in action.parameters.items()}
    for rule in used:
        if rule not in catalog:
            yield f"{name}: 未登録の {kind} '{rule}'"
            continue
        for parameter, object_type in catalog[rule].items():
            if declared.get(parameter) != object_type:
                yield f"{name}: {rule} にはパラメータ '{parameter}' ({object_type}) が必要"
