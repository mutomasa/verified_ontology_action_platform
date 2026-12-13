"""Action の入力と判定結果。"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Annotated

from pydantic import StringConstraints

from backend.domain.entities import Assignment, Entity
from backend.domain.reasons import ReasonCode
from backend.domain.snapshot import Snapshot

RequestId = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class ActionCommand(Entity):
    """actor は含めない。実行主体はサーバ側で解決する。"""

    request_id: RequestId
    action_type: str
    parameters: dict[str, str]


@dataclass(frozen=True)
class Decision:
    reason_codes: tuple[ReasonCode, ...]
    post_snapshot: Snapshot
    created_assignments: tuple[Assignment, ...] = ()
    guard_results: Mapping[str, tuple[ReasonCode, ...]] = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        return not self.reason_codes
