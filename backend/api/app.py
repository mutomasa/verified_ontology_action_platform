"""FastAPI アプリケーションの組み立て。"""

from collections.abc import Sequence

from fastapi import FastAPI

from backend.api.health import build_health_router
from backend.api.probes import Probe, build_probes
from backend.settings import Settings


def create_app(probes: Sequence[Probe]) -> FastAPI:
    app = FastAPI(title="Verified Ontology Action Platform")
    app.include_router(build_health_router(probes))
    return app


def create_default_app() -> FastAPI:
    """uvicorn の factory。設定不足は起動時に失敗する。"""
    return create_app(build_probes(Settings()))
