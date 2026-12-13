"""ガードの登録簿。オントロジーから参照できるのはここに登録した ID だけ。"""

from collections.abc import Callable

from backend.domain.guards import assignment
from backend.domain.guards.context import AssignmentContext, MissingFactError
from backend.domain.reasons import ReasonCode

Guard = Callable[[AssignmentContext], tuple[ReasonCode, ...]]

GUARDS: dict[str, Guard] = {
    "PERSON_ACTIVE": assignment.person_active,
    "ROLE_MATCH": assignment.role_match,
    "SKILL_MATCH": assignment.skill_match,
    "CAPACITY_OK": assignment.capacity_ok,
    "NO_COI": assignment.no_conflict_of_interest,
    "NO_SOD_CONFLICT": assignment.no_sod_conflict,
    "TASK_ASSIGNABLE": assignment.task_assignable,
    "DEPENDENCIES_DONE": assignment.dependencies_done,
}

_ASSIGNMENT_PARAMETERS = {"taskId": "Task", "personId": "Person"}
GUARD_CATALOG = {guard_id: _ASSIGNMENT_PARAMETERS for guard_id in GUARDS}

__all__ = ["GUARDS", "GUARD_CATALOG", "AssignmentContext", "Guard", "MissingFactError"]
