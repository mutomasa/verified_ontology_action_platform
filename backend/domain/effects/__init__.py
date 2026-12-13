"""効果の登録簿。効果は DB に触れず、作成する配置を返すだけ。"""

from collections.abc import Callable
from dataclasses import dataclass

from backend.domain.entities import Assignment
from backend.domain.guards import AssignmentContext


@dataclass(frozen=True)
class EffectContext:
    candidate: AssignmentContext
    actor_id: str
    request_id: str


Effect = Callable[[EffectContext], tuple[Assignment, ...]]


def create_proposed_assignment(context: EffectContext) -> tuple[Assignment, ...]:
    """ID は requestId から決める。評価が決定論的になり、全構成で同じ ID になる。"""
    return (
        Assignment(
            id=f"ASG-{context.request_id}",
            task_id=context.candidate.task.id,
            person_id=context.candidate.person.id,
            status="PROPOSED",
            created_by=context.actor_id,
            approved_by=None,
            version=1,
        ),
    )


def append_audit(_: EffectContext) -> tuple[Assignment, ...]:
    """業務状態は変えない。監査の追記は、拒否時も含めて Action Gateway が必ず行う。"""
    return ()


EFFECTS: dict[str, Effect] = {
    "CREATE_PROPOSED_ASSIGNMENT": create_proposed_assignment,
    "APPEND_AUDIT": append_audit,
}

EFFECT_CATALOG: dict[str, dict[str, str]] = {
    "CREATE_PROPOSED_ASSIGNMENT": {"taskId": "Task", "personId": "Person"},
    "APPEND_AUDIT": {},
}

__all__ = ["EFFECTS", "EFFECT_CATALOG", "Effect", "EffectContext"]
