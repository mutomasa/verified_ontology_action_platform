.DEFAULT_GOAL := help
.PHONY: help up down migrate seed seed-data reset test test-unit test-integration verify conformance demo benchmark

help: ## ターゲット一覧
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 20

.env:
	@echo ".env がありません。cp .env.example .env を実行してください。" >&2; exit 1

up: .env ## コンテナを build して起動し healthcheck を待つ
	docker compose up -d --build --wait

down: ## 停止（volume は保持）
	docker compose down

migrate: .env ## schema / 制約を作成（現状 yaml-pg のみ）
	uv run alembic upgrade head

seed-data: ## data/seed/*.json を再生成（seed=42、決定論的）
	uv run python -m scripts.seed.generate

seed: .env ## 空の DB に seed を投入（現状 yaml-pg のみ。既存データは上書きしない）
	uv run python -m scripts.seed.load_postgres

reset: .env ## 【破壊操作】業務データと監査を全削除。seed し直さない。CONFIRM=yes が必要
	@test "$(CONFIRM)" = yes || { echo "全データを削除します。実行するには: make reset CONFIRM=yes" >&2; exit 1; }
	uv run python -m scripts.reset

test: .env ## unit + integration（結果は tests/results/）
	scripts/record_test.sh all tests/unit tests/integration

test-unit: ## unit のみ（DB 不要）
	scripts/record_test.sh unit tests/unit

test-integration: .env ## integration のみ（make up が必要）
	scripts/record_test.sh integration tests/integration

# 未実装のターゲットは成功を装わず非0で終了する。
verify: ## 未実装（Phase 2）
	@echo "未実装: make verify は Phase 2 で実装します" >&2; exit 2
conformance: ## 未実装（Phase 3〜4）
	@echo "未実装: make conformance は Phase 3〜4 で実装します" >&2; exit 2
demo: ## 未実装（Phase 5）
	@echo "未実装: make demo は Phase 5 で実装します" >&2; exit 2
benchmark: ## 未実装（Phase 6）
	@echo "未実装: make benchmark は Phase 6 で実装します" >&2; exit 2
