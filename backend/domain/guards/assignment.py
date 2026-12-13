"""配置に関する登録済みガード。空タプルなら合格、そうでなければ拒否理由を返す。"""

from collections.abc import Iterable

from backend.domain.entities import PersonSkill, SkillRequirement
from backend.domain.guards.context import AssignmentContext, MissingFactError
from backend.domain.load import weekly_load
from backend.domain.reasons import ReasonCode

Reasons = tuple[ReasonCode, ...]


def _reason_if(condition: bool, code: ReasonCode) -> Reasons:
    return (code,) if condition else ()


def person_active(context: AssignmentContext) -> Reasons:
    return _reason_if(not context.person.active, ReasonCode.PERSON_INACTIVE)


def role_match(context: AssignmentContext) -> Reasons:
    roles = {
        r.role_id for r in context.snapshot.person_roles if r.person_id == context.person.id
    }
    return _reason_if(context.task.required_role not in roles, ReasonCode.ROLE_MISMATCH)


def skill_match(context: AssignmentContext) -> Reasons:
    requirements = [
        r for r in context.snapshot.requirements if r.task_id == context.task.id
    ]
    if not requirements:
        raise MissingFactError(f"requirements of {context.task.id}")
    codes = [code for r in requirements for code in _requirement_reasons(context, r)]
    return tuple(code for code in ReasonCode if code in codes)


def _requirement_reasons(context: AssignmentContext, requirement: SkillRequirement) -> Reasons:
    sufficient = [
        s for s in _skills_satisfying(context, requirement.skill_id)
        if s.level >= requirement.min_level
    ]
    if not sufficient:
        return (ReasonCode.SKILL_INSUFFICIENT,)
    expired = all(s.valid_until_week < context.task.week for s in sufficient)
    return _reason_if(expired, ReasonCode.SKILL_EXPIRED)


def _skills_satisfying(context: AssignmentContext, skill_id: str) -> Iterable[PersonSkill]:
    """本人の保有スキルのうち、要求スキルそのもの、またはその下位スキル。"""
    hierarchy = context.policies.skill_hierarchy
    return (
        s for s in context.snapshot.person_skills
        if s.person_id == context.person.id
        and (s.skill_id == skill_id or skill_id in hierarchy.get(s.skill_id, ()))
    )


def capacity_ok(context: AssignmentContext) -> Reasons:
    load = weekly_load(
        context.snapshot, context.person.id, context.task.week,
        context.policies.capacity_counted_statuses,
    )
    projected = load + context.task.workload_minutes
    return _reason_if(
        projected > context.person.capacity_minutes_per_week, ReasonCode.CAPACITY_EXCEEDED
    )


def no_conflict_of_interest(context: AssignmentContext) -> Reasons:
    supplier_id = context.case.supplier_id
    conflicted = any(
        c.active and c.person_id == context.person.id and c.supplier_id == supplier_id
        for c in context.snapshot.conflicts
    )
    return _reason_if(conflicted, ReasonCode.CONFLICT_OF_INTEREST)


def no_sod_conflict(context: AssignmentContext) -> Reasons:
    conflicted = _holds_conflicting_role(context) or _is_conflicting_requester(context)
    return _reason_if(conflicted, ReasonCode.SOD_CONFLICT)


def _holds_conflicting_role(context: AssignmentContext) -> bool:
    new_role = context.task.required_role
    return any(
        tuple(sorted((role, new_role))) in context.policies.sod_conflicting_roles
        for role in _roles_in_case(context)
    )


def _roles_in_case(context: AssignmentContext) -> set[str]:
    """本人が同一案件で担当している、または完了したタスクのロール。"""
    assigned = {
        a.task_id for a in context.snapshot.assignments
        if a.person_id == context.person.id
        and a.status in context.policies.sod_counted_statuses
    }
    return {
        t.required_role for t in context.snapshot.tasks
        if t.id in assigned and t.case_id == context.task.case_id
    }


def _is_conflicting_requester(context: AssignmentContext) -> bool:
    return (
        context.task.required_role in context.policies.requester_conflicting_roles
        and context.case.requester_id == context.person.id
    )


def task_assignable(context: AssignmentContext) -> Reasons:
    assigned = any(
        a.is_active and a.task_id == context.task.id for a in context.snapshot.assignments
    )
    return (
        *_reason_if(assigned, ReasonCode.TASK_ALREADY_ASSIGNED),
        *_reason_if(context.task.status != "OPEN", ReasonCode.TASK_NOT_ASSIGNABLE),
    )


def dependencies_done(context: AssignmentContext) -> Reasons:
    predecessors = {
        d.predecessor_id for d in context.snapshot.dependencies if d.task_id == context.task.id
    }
    done = {t.id for t in context.snapshot.tasks if t.status == "DONE"}
    return _reason_if(not predecessors <= done, ReasonCode.DEPENDENCY_NOT_DONE)
