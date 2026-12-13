"""Action Gateway が依存する永続化インターフェース。DB 固有の事情は実装側に閉じ込める。"""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Literal, Protocol

from backend.domain.entities import Assignment
from backend.domain.snapshot import Snapshot


@dataclass(frozen=True)
class ActionLogEntry:
    request_id: str
    pattern_id: str
    action_type: str
    actor_id: str
    inputs: dict[str, str]
    result: Literal["APPLIED", "REJECTED"]
    reasons: tuple[str, ...]
    pre_state_hash: str
    post_state_hash: str
    spec_hash: str


class UnitOfWork(Protocol):
    """1トランザクション内の操作。"""

    def acquire_write_lock(self) -> None:
        """全書込みを直列化するロック。snapshot を読む前に獲得する。"""

    def load_snapshot(self) -> Snapshot: ...

    def has_request(self, request_id: str) -> bool: ...

    def add_assignments(self, assignments: tuple[Assignment, ...]) -> None: ...

    def append_action_log(self, entry: ActionLogEntry) -> None: ...


class Repository(Protocol):
    def transaction(self) -> AbstractContextManager[UnitOfWork]:
        """正常終了で commit、例外で全体を rollback する。"""
