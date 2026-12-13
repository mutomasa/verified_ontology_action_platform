# ADR-0001: リポジトリと開発環境

- 日付: 2026-12-13
- 状態: 採用（「提案」と書いた節を除く）

## 決定: バージョン固定（2026-12-13 に公式レジストリで確認）

| 対象 | 採用 | 固定方法 |
|---|---|---|
| Python | 3.12 系 | `.python-version`、`requires-python`、Docker は 3.12.16 の digest |
| Python 依存 | FastAPI 0.168 / SQLAlchemy 2.1 / psycopg 3.3 / Alembic 1.20 / Pydantic 2.14 / neo4j driver 6.4 ほか | `uv.lock` |
| PostgreSQL | 17.12 | tag + digest |
| Neo4j | 5.26.35 Community（LTS） | tag + digest |
| Quint CLI | ホストに 0.35.0 あり | 未固定。Phase 2 で決める |

公式イメージは amd64 / arm64 の両方を公開している。実機で確認したのは amd64 だけで、arm64 は未確認。

`pydantic-settings` は、`.env` と環境変数を型付きで読み、接続情報の欠落を起動時に検出するために追加した。

## 決定: Neo4j のホスト側ポートを 27xxx に変更

plan.md §13 の提案（7474〜7476 / 7687〜7689）のうち 7474 と 7687 は、開発機の別プロセスが使用中だった。
既存プロセスを止めないよう 27474〜27476 / 27687〜27689 を既定にし、`.env` で変更できるようにした。
コンテナ内部は標準の 7474 / 7687 のまま。

## 決定: Neo4j は3台を常時起動する

heap 512MB / page cache 256MB で、起動直後の実測は1台あたり約 790〜820MiB（`docker stats`）。
負荷が小さいため Compose profile による順次起動は導入しない。

## 決定: frontend と verifier は各 Phase で compose に追加する

中身がない段階でサービスだけ定義すると `make up` が壊れるか、動いているように見えてしまうため。

## 提案（未決定）: 型チェック・lint・format

**ruff**（lint / format）と **mypy**（型）を推奨する。uv と相性がよく、設定が `pyproject.toml` に収まる。
CLAUDE.md §8 に従い、確認が取れるまで導入していない。
