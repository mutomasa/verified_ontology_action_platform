"""純粋関数 evaluate_action: 許可/拒否・理由・事後 snapshot を返す。副作用はない。"""

from backend.domain.actions.models import ActionCommand, Decision
from backend.domain.effects import EFFECTS, EffectContext
from backend.domain.entities import Actor
from backend.domain.guards import GUARDS, AssignmentContext, MissingFactError
from backend.domain.reasons import ReasonCode, in_fixed_order
from backend.domain.snapshot import Snapshot
from backend.ontology.ir import ActionType, OntologyIR

COLLECTIONS = {"Task": "tasks", "Person": "persons"}


def evaluate_action(
    ontology: OntologyIR, snapshot: Snapshot, actor: Actor, command: ActionCommand
) -> Decision:
    action = ontology.actions.get(command.action_type)
    reason = _precondition_failure(action, snapshot, actor, command)
    if reason is not None:
        return Decision((reason,), snapshot)

    candidate = AssignmentContext(
        snapshot=snapshot,
        policies=ontology.policies,
        task=snapshot.find("tasks", command.parameters["taskId"]),
        person=snapshot.find("persons", command.parameters["personId"]),
    )
    results = {guard_id: _run_guard(guard_id, candidate) for guard_id in action.guards}
    reasons = in_fixed_order(code for codes in results.values() for code in codes)
    if reasons:
        return Decision(reasons, snapshot, guard_results=results)

    context = EffectContext(candidate, actor.id, command.request_id)
    created = tuple(a for effect_id in action.effects for a in EFFECTS[effect_id](context))
    return Decision((), snapshot.with_assignments(created), created, results)


def _precondition_failure(
    action: ActionType | None, snapshot: Snapshot, actor: Actor, command: ActionCommand
) -> ReasonCode | None:
    """ガードを安全に評価できる前提を確認する。満たさなければガードは評価しない。"""
    if action is None:
        return ReasonCode.UNKNOWN_ACTION
    if not (set(action.guards) <= GUARDS.keys() and set(action.effects) <= EFFECTS.keys()):
        return ReasonCode.UNKNOWN_RULE
    if not set(actor.role_ids) & set(action.authorized_roles):
        return ReasonCode.ACTION_NOT_AUTHORIZED
    if command.parameters.keys() != action.parameters.keys():
        return ReasonCode.INVALID_PARAMETERS
    if not _all_objects_exist(action, snapshot, command):
        return ReasonCode.OBJECT_NOT_FOUND
    return None


def _all_objects_exist(action: ActionType, snapshot: Snapshot, command: ActionCommand) -> bool:
    return all(
        snapshot.find(COLLECTIONS[definition.object_type], command.parameters[name]) is not None
        for name, definition in action.parameters.items()
    )


def _run_guard(guard_id: str, candidate: AssignmentContext) -> tuple[ReasonCode, ...]:
    try:
        return GUARDS[guard_id](candidate)
    except MissingFactError:
        return (ReasonCode.INSUFFICIENT_INFORMATION,)
