"""Alembic 実行環境。接続先は Settings から取り、テストは attributes で接続を渡す。"""

from alembic import context
from sqlalchemy import Connection, create_engine

from backend.settings import Settings


def _migrate(connection: Connection) -> None:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


def _run() -> None:
    if context.is_offline_mode():
        raise RuntimeError("offline mode には対応していません")
    provided = context.config.attributes.get("connection")
    if provided is not None:
        _migrate(provided)
        return
    with create_engine(Settings().postgres_url()).connect() as connection:
        _migrate(connection)


_run()
