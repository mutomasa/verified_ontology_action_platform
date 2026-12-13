"""AssignPerson を PostgreSQL のトランザクション内で実行する（D01〜D07, R10）。"""

import threading
from contextlib import contextmanager

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from backend.domain.actions import ActionCommand
from backend.domain.load import weekly_load
from backend.domain.snapshot import snapshot_hash
from backend.ontology.ir import spec_hash
from backend.services.action_gateway import (
    AuthenticationError, DuplicateRequestError, PostconditionError,
)
from tests.integration.conftest import SCHEMA


def _command(person_id, request_id="REQ-1", task_id="T001"):
    return ActionCommand(
        request_id=request_id, action_type="AssignPerson",
        parameters={"taskId": task_id, "personId": person_id},
    )


def _load(repository):
    with repository.transaction() as tx:
        return tx.load_snapshot()


@pytest.fixture
def gateway(make_gateway, repository):
    return make_gateway(repository)


def test_d01_applied_and_persisted(gateway, repository, ontology):
    result = gateway.execute("manager-token", _command("P001"))

    assert (result.status, result.reason_codes) == ("APPLIED", ())
    after = _load(repository)
    created = after.find("assignments", "ASG-REQ-1")
    assert (created.person_id, created.status, created.created_by) == ("P001", "PROPOSED", "A001")
    counted = ontology.policies.capacity_counted_statuses
    assert weekly_load(after, "P001", "2027-W01", counted) == 2280
    assert result.post_state_hash == snapshot_hash(after) != result.pre_state_hash


def test_applied_action_is_audited(gateway, action_logs, ontology):
    result = gateway.execute("manager-token", _command("P001"))

    (log,) = action_logs()
    assert log["created_at"] is not None
    expected = {
        "request_id": "REQ-1", "pattern_id": "yaml-pg", "action_type": "AssignPerson",
        "actor_id": "A001", "inputs": {"taskId": "T001", "personId": "P001"},
        "result": "APPLIED", "reasons": [], "pre_state_hash": result.pre_state_hash,
        "post_state_hash": result.post_state_hash, "spec_hash": spec_hash(ontology),
    }
    assert {key: log[key] for key in expected} == expected


@pytest.mark.parametrize(
    ("person_id", "reason"),
    [
        pytest.param("P002", "CAPACITY_EXCEEDED", id="D02"),
        pytest.param("P003", "SKILL_INSUFFICIENT", id="D03"),
        pytest.param("P004", "CONFLICT_OF_INTEREST", id="D04"),
        pytest.param("P007", "PERSON_INACTIVE", id="D05"),
    ],
)
def test_rejection_keeps_state_and_is_audited(
    gateway, repository, action_logs, seed_snapshot, person_id, reason
):
    result = gateway.execute("manager-token", _command(person_id))

    assert (result.status, result.reason_codes) == ("REJECTED", (reason,))
    assert _load(repository) == seed_snapshot
    assert result.pre_state_hash == result.post_state_hash == snapshot_hash(seed_snapshot)
    (log,) = action_logs()
    assert (log["result"], log["reasons"]) == ("REJECTED", [reason])


def test_d06_sod_conflict(make_gateway, seeded, fixture_snapshot):
    gateway = make_gateway(seeded(fixture_snapshot("boundary")))
    result = gateway.execute("manager-token", _command("P006", task_id="X-APPROVAL"))
    assert (result.status, result.reason_codes) == ("REJECTED", ("SOD_CONFLICT",))


def test_d07_second_person_is_rejected(gateway, repository):
    gateway.execute("manager-token", _command("P001"))
    result = gateway.execute("manager-token", _command("P006", "REQ-2"))

    assert (result.status, result.reason_codes) == ("REJECTED", ("TASK_ALREADY_ASSIGNED",))
    assert [a.person_id for a in _load(repository).assignments if a.task_id == "T001"] == ["P001"]


def test_capacity_is_revalidated_against_committed_state(gateway):
    """1件目で 2280 分になった P001 への追加は、DB の最新状態で拒否される。"""
    gateway.execute("manager-token", _command("P001"))
    result = gateway.execute("manager-token", _command("P001", "REQ-2", task_id="T081"))
    assert "CAPACITY_EXCEEDED" in result.reason_codes


def test_unauthorized_actor_is_rejected_and_audited(gateway, action_logs):
    result = gateway.execute("buyer-token", _command("P001"))
    assert result.reason_codes == ("ACTION_NOT_AUTHORIZED",)
    assert action_logs()[0]["actor_id"] == "A004"


@pytest.mark.parametrize("token", ["", "wrong", "A001", "ghost-token"])
def test_unauthenticated_request_changes_nothing(
    gateway, repository, action_logs, seed_snapshot, token
):
    with pytest.raises(AuthenticationError):
        gateway.execute(token, _command("P001"))
    assert (_load(repository), action_logs()) == (seed_snapshot, [])


def test_actor_id_in_the_input_is_refused():
    with pytest.raises(ValidationError):
        ActionCommand(request_id="R", action_type="AssignPerson", parameters={}, actor_id="A001")


@pytest.mark.parametrize("second", ["P001", "P006"])
def test_reused_request_id_never_writes_twice(gateway, repository, action_logs, second):
    """Phase 1 は一律拒否。同じ payload に以前の結果を返す処理（R11）は Phase 3。"""
    gateway.execute("manager-token", _command("P001"))
    before = _load(repository)

    with pytest.raises(DuplicateRequestError):
        gateway.execute("manager-token", _command(second))
    assert _load(repository) == before
    assert len(action_logs()) == 1


class _FaultyRepository:
    """実 DB の UnitOfWork の1メソッドだけを差し替える。"""

    def __init__(self, inner, method, replacement):
        self.inner, self.method, self.replacement = inner, method, replacement

    @contextmanager
    def transaction(self):
        with self.inner.transaction() as tx:
            setattr(tx, self.method, self.replacement)
            yield tx


def _fail(*_):
    raise RuntimeError("監査の書込みに失敗")


def test_failed_audit_rolls_back_the_assignment(
    make_gateway, repository, action_logs, seed_snapshot
):
    gateway = make_gateway(_FaultyRepository(repository, "append_action_log", _fail))
    with pytest.raises(RuntimeError):
        gateway.execute("manager-token", _command("P001"))
    assert (_load(repository), action_logs()) == (seed_snapshot, [])


def test_lost_write_is_caught_by_the_postcondition(make_gateway, repository, action_logs):
    """効果が DB に反映されなければ、APPLIED と記録せずに失敗する。"""
    gateway = make_gateway(_FaultyRepository(repository, "add_assignments", lambda _: None))
    with pytest.raises(PostconditionError):
        gateway.execute("manager-token", _command("P001"))
    assert action_logs() == []


def test_gateway_waits_for_the_domain_lock(engine, gateway):
    """他の TX が domain_lock を持つ間は進まず、解放後に完了する。"""
    results = []
    worker = threading.Thread(
        target=lambda: results.append(gateway.execute("manager-token", _command("P001")))
    )
    with engine.begin() as connection:
        connection.execute(text(f"SELECT id FROM {SCHEMA}.domain_lock FOR UPDATE"))
        worker.start()
        worker.join(timeout=1.0)
        assert worker.is_alive() and results == []
    worker.join(timeout=10)
    assert [r.status for r in results] == ["APPLIED"]
