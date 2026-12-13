"""REST `/health`（プロセスの生存）と `/ready`（依存サービスの疎通）。"""

import logging
from collections.abc import Sequence

from fastapi import APIRouter, Response, status

from backend.api.probes import Probe

logger = logging.getLogger(__name__)


def _run(probe: Probe) -> str:
    """例外の詳細は接続情報を含みうるため、応答には型名だけを返しログに残す。"""
    try:
        probe.check()
    except Exception as error:
        logger.warning("readiness probe failed: %s", probe.name, exc_info=True)
        return f"error: {type(error).__name__}"
    return "ok"


def build_health_router(probes: Sequence[Probe]) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/ready")
    def ready(response: Response) -> dict[str, object]:
        checks = {probe.name: _run(probe) for probe in probes}
        is_ready = bool(checks) and all(result == "ok" for result in checks.values())
        if not is_ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "ready" if is_ready else "not_ready", "checks": checks}

    return router
