"""Action Gateway: 業務データを書き込む唯一の通常経路。

1トランザクション内で「ロック → snapshot 読込 → 評価 → 効果適用 → 事後条件確認 → 監査」を行う。
"""

from dataclasses import dataclass
from typing import Literal

from backend.domain.actions import (
    ActionCommand, Decision, evaluate_action, find_invariant_violations,
)
from backend.domain.entities import Actor
from backend.domain.snapshot import Snapshot, snapshot_hash
from backend.ontology.ir import OntologyIR, spec_hash
from backend.repositories.base import ActionLogEntry, Repository, UnitOfWork
from backend.services.action_gateway.actors import ActorResolver, AuthenticationError


class DuplicateRequestError(RuntimeError):
    """requestId が使用済み。以前の結果を返す処理（R11）は Phase 3 で実装する。"""


class PostconditionError(RuntimeError):
    """適用後の DB 状態が、評価で予測した状態または不変条件と一致しない。"""


@dataclass(frozen=True)
class ActionResult:
    request_id: str
    status: Literal["APPLIED", "REJECTED"]
    reason_codes: tuple[str, ...]
    pre_state_hash: str
    post_state_hash: str
    spec_hash: str


class ActionGateway:
    def __init__(
        self, pattern_id: str, ontology: OntologyIR, repository: Repository, actors: ActorResolver
    ):
        self._pattern_id = pattern_id
        self._ontology = ontology
        self._spec_hash = spec_hash(ontology)
        self._repository = repository
        self._actors = actors

    def execute(self, token: str, command: ActionCommand) -> ActionResult:
        actor_id = self._actors.resolve(token)
        with self._repository.transaction() as tx:
            tx.acquire_write_lock()
            if tx.has_request(command.request_id):
                raise DuplicateRequestError(command.request_id)
            before = tx.load_snapshot()
            actor = _require_actor(before, actor_id)
            decision = evaluate_action(self._ontology, before, actor, command)
            if decision.allowed:
                self._apply(tx, decision)
            result = self._result(command, before, decision)
            tx.append_action_log(self._log_entry(actor, command, result))
        return result

    def _apply(self, tx: UnitOfWork, decision: Decision) -> None:
        """効果を書き込み、DB を読み直して予測どおりの状態になったことを確認する。"""
        tx.add_assignments(decision.created_assignments)
        after = tx.load_snapshot()
        if snapshot_hash(after) != snapshot_hash(decision.post_snapshot):
            raise PostconditionError("DB の事後状態が評価結果と一致しません")
        violations = find_invariant_violations(self._ontology.policies, after)
        if violations:
            raise PostconditionError("; ".join(violations))

    def _result(
        self, command: ActionCommand, before: Snapshot, decision: Decision
    ) -> ActionResult:
        return ActionResult(
            request_id=command.request_id,
            status="APPLIED" if decision.allowed else "REJECTED",
            reason_codes=tuple(str(code) for code in decision.reason_codes),
            pre_state_hash=snapshot_hash(before),
            post_state_hash=snapshot_hash(decision.post_snapshot),
            spec_hash=self._spec_hash,
        )

    def _log_entry(
        self, actor: Actor, command: ActionCommand, result: ActionResult
    ) -> ActionLogEntry:
        return ActionLogEntry(
            request_id=command.request_id, pattern_id=self._pattern_id,
            action_type=command.action_type, actor_id=actor.id, inputs=command.parameters,
            result=result.status, reasons=result.reason_codes,
            pre_state_hash=result.pre_state_hash, post_state_hash=result.post_state_hash,
            spec_hash=result.spec_hash,
        )


def _require_actor(snapshot: Snapshot, actor_id: str) -> Actor:
    actor = snapshot.find("actors", actor_id)
    if actor is None:
        raise AuthenticationError("認証できません")
    return actor
