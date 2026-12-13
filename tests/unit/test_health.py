"""REST `/health`・`/ready` の単体テスト（DB には接続しない）。"""

from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.api.probes import Probe


def _ok() -> None:
    return None


def _down() -> None:
    raise ConnectionError("password=secret host=db")


def _client(*probes: Probe) -> TestClient:
    return TestClient(create_app(probes))


def test_health_is_ok_even_if_dependencies_are_down():
    response = _client(Probe("postgres", _down)).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_is_ok_when_all_probes_pass():
    response = _client(Probe("postgres", _ok), Probe("neo4j-owl", _ok)).get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "neo4j-owl": "ok"},
    }


def test_ready_is_503_and_names_the_failed_dependency():
    response = _client(Probe("postgres", _down), Probe("neo4j-owl", _ok)).get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"postgres": "error: ConnectionError", "neo4j-owl": "ok"},
    }


def test_ready_does_not_leak_connection_details():
    assert "secret" not in _client(Probe("postgres", _down)).get("/ready").text


def test_ready_without_probes_is_not_ready():
    """確認対象が空のとき「準備完了」と誤報しない（fail closed）。"""
    assert _client().get("/ready").status_code == 503
