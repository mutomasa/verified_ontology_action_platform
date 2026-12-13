"""拒否理由コード。定義順がそのまま応答の固定順になる。"""

from collections.abc import Iterable
from enum import StrEnum


class ReasonCode(StrEnum):
    # 評価の前提（これらが出たらガードは評価しない）
    UNKNOWN_ACTION = "UNKNOWN_ACTION"
    UNKNOWN_RULE = "UNKNOWN_RULE"
    ACTION_NOT_AUTHORIZED = "ACTION_NOT_AUTHORIZED"
    INVALID_PARAMETERS = "INVALID_PARAMETERS"
    OBJECT_NOT_FOUND = "OBJECT_NOT_FOUND"
    # ガード
    INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"
    PERSON_INACTIVE = "PERSON_INACTIVE"
    ROLE_MISMATCH = "ROLE_MISMATCH"
    SKILL_INSUFFICIENT = "SKILL_INSUFFICIENT"
    SKILL_EXPIRED = "SKILL_EXPIRED"
    CAPACITY_EXCEEDED = "CAPACITY_EXCEEDED"
    CONFLICT_OF_INTEREST = "CONFLICT_OF_INTEREST"
    SOD_CONFLICT = "SOD_CONFLICT"
    TASK_ALREADY_ASSIGNED = "TASK_ALREADY_ASSIGNED"
    TASK_NOT_ASSIGNABLE = "TASK_NOT_ASSIGNABLE"
    DEPENDENCY_NOT_DONE = "DEPENDENCY_NOT_DONE"


_ORDER = {code: index for index, code in enumerate(ReasonCode)}


def in_fixed_order(codes: Iterable[ReasonCode]) -> tuple[ReasonCode, ...]:
    return tuple(sorted(set(codes), key=_ORDER.__getitem__))
