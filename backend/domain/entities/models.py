"""調達ドメインのエンティティ（plan.md §4.2）。すべて不変で、未知の属性を受け付けない。"""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, Field, StrictBool, StrictInt, StringConstraints,
)
from pydantic.alias_generators import to_camel

Id = Annotated[str, StringConstraints(strict=True, min_length=1)]
Week = Annotated[
    str, StringConstraints(strict=True, pattern=r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$")
]
NonNegative = Annotated[StrictInt, Field(ge=0)]
Positive = Annotated[StrictInt, Field(gt=0)]
SkillLevel = Annotated[StrictInt, Field(ge=1, le=5)]

RoleId = Literal["BUYER", "LEGAL", "APPROVER", "INSPECTOR", "MANAGER"]
Stage = Literal[
    "REQUIREMENTS", "RFQ", "EVALUATION", "NEGOTIATION",
    "CONTRACT_REVIEW", "APPROVAL", "DELIVERY", "INSPECTION",
]
TaskStatus = Literal["OPEN", "IN_PROGRESS", "DONE"]
AssignmentStatus = Literal["PROPOSED", "CONFIRMED", "COMPLETED", "CANCELLED"]
CaseStatus = Literal["IN_PROGRESS", "APPROVED", "CLOSED"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]

ACTIVE_ASSIGNMENT_STATUSES: frozenset[AssignmentStatus] = frozenset({"PROPOSED", "CONFIRMED"})


class Entity(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class Person(Entity):
    id: Id
    name: str
    department_id: Id
    active: StrictBool
    capacity_minutes_per_week: NonNegative


class Skill(Entity):
    id: Id
    name: str
    parent_skill_id: Id | None


class PersonSkill(Entity):
    person_id: Id
    skill_id: Id
    level: SkillLevel
    valid_until_week: Week


class Role(Entity):
    id: RoleId
    name: str


class PersonRole(Entity):
    person_id: Id
    role_id: RoleId


class Department(Entity):
    id: Id
    name: str


class Supplier(Entity):
    id: Id
    name: str
    risk_level: RiskLevel


class ProcurementCase(Entity):
    id: Id
    category: str
    amount_jpy: NonNegative = Field(alias="amountJPY")
    supplier_id: Id
    status: CaseStatus
    requester_id: Id


class Task(Entity):
    id: Id
    case_id: Id
    stage: Stage
    status: TaskStatus
    week: Week
    workload_minutes: Positive
    required_role: RoleId
    priority: Annotated[StrictInt, Field(ge=1, le=5)]


class SkillRequirement(Entity):
    task_id: Id
    skill_id: Id
    min_level: SkillLevel


class TaskDependency(Entity):
    task_id: Id
    predecessor_id: Id


class Assignment(Entity):
    id: Id
    task_id: Id
    person_id: Id
    status: AssignmentStatus
    created_by: Id
    approved_by: Id | None
    version: Positive

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_ASSIGNMENT_STATUSES


class ConflictOfInterest(Entity):
    person_id: Id
    supplier_id: Id
    active: StrictBool


class Actor(Entity):
    """操作主体。配置される Person とは別概念。"""

    id: Id
    person_id: Id | None
    role_ids: Annotated[tuple[RoleId, ...], AfterValidator(lambda ids: tuple(sorted(set(ids))))]
