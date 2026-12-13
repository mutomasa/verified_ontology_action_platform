"""Canonical Ontology IR（plan.md §6.1）。各 loader が自身の原本から生成する。"""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

Name = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$")]
# 集合として扱う列。順序は意味を持たないため整列・重複排除する。
NameSet = Annotated[tuple[Name, ...], AfterValidator(lambda names: tuple(sorted(set(names))))]


class IRModel(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class PropertyDef(IRModel):
    type: Literal["string", "integer", "boolean", "isoWeek", "enum", "enumList"]
    required: bool
    values: NameSet = ()
    minimum: int | None = None
    maximum: int | None = None

    @model_validator(mode="after")
    def _values_only_for_enum(self) -> Self:
        if self.type.startswith("enum") != bool(self.values):
            raise ValueError("values は enum / enumList のときだけ、1件以上指定する")
        return self


class ObjectType(IRModel):
    key: Name
    properties: dict[Name, PropertyDef]


class LinkType(IRModel):
    from_: Name = Field(alias="from")
    to: Name
    cardinality: Literal["one_to_one", "one_to_many", "many_to_one", "many_to_many"]
    properties: dict[Name, PropertyDef] = {}


class ActionParameter(IRModel):
    type: Literal["objectRef"]
    object_type: Name


class ActionType(IRModel):
    target: Name
    parameters: dict[Name, ActionParameter]
    authorized_roles: NameSet
    guards: NameSet
    effects: tuple[Name, ...]


class Policies(IRModel):
    """ガードが参照する業務ポリシー。skill_hierarchy は推移閉包（スキル → 全上位スキル）。"""

    skill_hierarchy: dict[Name, NameSet]
    capacity_counted_statuses: NameSet
    sod_counted_statuses: NameSet
    sod_conflicting_roles: tuple[tuple[Name, Name], ...]
    requester_conflicting_roles: NameSet

    @model_validator(mode="after")
    def _normalize_role_pairs(self) -> Self:
        pairs = {tuple(sorted(pair)) for pair in self.sod_conflicting_roles}
        object.__setattr__(self, "sod_conflicting_roles", tuple(sorted(pairs)))
        return self


class SourceRef(IRModel):
    """原本の出所。比較 hash には含めない。"""

    path: str
    sha256: str


class OntologyIR(IRModel):
    ir_version: Literal["1.0"]
    objects: dict[Name, ObjectType]
    links: dict[Name, LinkType]
    actions: dict[Name, ActionType]
    policies: Policies
    provenance: tuple[SourceRef, ...] = ()
