"""YAML 各ファイルの構造。IR と違い、スキル階層は直接の親子だけを書く。"""

from typing import Literal

from backend.ontology.ir.models import ActionType, IRModel, LinkType, Name, NameSet, ObjectType


class _Document(IRModel):
    schema_version: Literal["1.0"]


class ObjectsDocument(_Document):
    objects: dict[Name, ObjectType]


class LinksDocument(_Document):
    links: dict[Name, LinkType]


class ActionsDocument(_Document):
    actions: dict[Name, ActionType]


class CapacityPolicy(IRModel):
    counted_statuses: NameSet


class SegregationPolicy(IRModel):
    conflicting_roles: tuple[tuple[Name, Name], ...]
    counted_statuses: NameSet
    requester_conflicting_roles: NameSet


class PolicySection(IRModel):
    skill_hierarchy: dict[Name, Name]
    capacity: CapacityPolicy
    segregation_of_duties: SegregationPolicy


class PoliciesDocument(_Document):
    policies: PolicySection
