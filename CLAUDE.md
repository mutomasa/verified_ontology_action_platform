# CLAUDE.md — verified_ontology_action_platform

- 作成日: 2026-12-13
- 本書は Claude Code が本プロジェクトで開発する際に毎回読む指示書。
- **仕様の正本は `docs/spec/plan.md`**。本書と plan.md が食い違う場合は plan.md を優先し、食い違いを報告する。
- タスク表: `docs/tasks/task.md` / 概要: `README.md`
- 現状: Phase 0・1 完了（yaml-pg の AssignPerson まで）。Phase 2 以降は未着手。

## 0. 会話・基本姿勢

- 会話・報告・コメントは日本語で行う。
- Python は **uv** を使う（`uv add` / `uv sync` / `uv run ...`）。pip を直接使わない。
- テストは **pytest**（必要に応じ Hypothesis）。Quint は `quint test`、E2E は Playwright。
- 関数・メソッドは小さく保ち、SOLID 原則に従う（単一責務、依存はインターフェース越し、Repository/Guard/Effect は差し替え可能に）。
- plan.md にない事項を勝手に確定させない。判断が必要なら案を示して確認するか、ADR に「提案」として記録する。

## 1. プロジェクト概要（要点）

- 題材: 調達業務（ProcurementCase / Task）における人材配置・承認・職務分離（SOD）。
- 業務オントロジーを「データの意味」だけでなく「業務操作（Action）と状態遷移の契約」として扱う。
- AI Agent / UI の提案を Action Gateway で検証し、安全な操作のみ DB に反映する。
- Quint で Action の組合せによる危険な状態遷移（稼働超過、SOD 違反等）を有限境界内で探索する。
- 非目的: Palantir 製品の再実装、実在社員の評価、本番人事システム、完全な OWL DL 推論、Quint による全体の数学的証明。

### 6パターン

| ID | オントロジー定義 | 格納 | 意味の取り出し |
|---|---|---|---|
| owl-pg | OWL/RDF Turtle | PostgreSQL | RDFLib + OWL RL + SHACL → IR → SQL |
| owl-neo | OWL/RDF Turtle | Neo4j | RDFLib + OWL RL + SHACL → IR → Cypher |
| yaml-pg | 独自YAML | PostgreSQL | YAML + JSON Schema/Pydantic → IR → SQL |
| yaml-neo | 独自YAML | Neo4j | YAML + JSON Schema/Pydantic → IR → Cypher |
| schema-pg | SQL DDL + COMMENT/metadata | PostgreSQL | pg_catalog / information_schema + metadata → IR |
| schema-neo | Neo4j DDL + schema metadata | Neo4j | SHOW CONSTRAINTS + metadata → IR |

- PostgreSQL は独立 schema（owl_demo / yaml_demo / schema_demo）、Neo4j は3コンテナ（neo4j-owl / neo4j-yaml / neo4j-schema）。
- 各パターンは同一 canonical ID・同一 seed・独立 action log。

## 2. 開発の進め方（必須）

- **Plan First**: 実装前に、対象 Phase の作業を具体的なファイル・テスト単位に分解して提示する（`docs/tasks/task.md` を更新）。
- **Test First**: 先に失敗するテスト（pytest / quint test）を書き、次に実装する。
- **機能開発後の単体テスト（必須）**: 機能を1つ開発するごとに、その機能の単体テストを実行する。テストコードは `tests/unit/`、実行結果は `tests/results/` に保存する。失敗した結果もそのまま残し、未実行のものを成功扱いしない。
- **UI より先に縦切り**: まず YAML × PostgreSQL → seed → AssignPerson（正常/異常系）を成立させる。
- Phase ごとに受入基準（task.md）を満たしてから次へ進む。Phase 0〜5 が MVP 必須、Phase 6 は任意（MVP 後に優先度相談）。
- 既存ファイルに破壊的変更をしない。依存バージョンと環境を最初に確認する。
- **Phase 完了ごとに更新する**:
  - `README.md`（ステータス、実行手順、実測値/未測定、既知の制約）
  - `docs/tasks/task.md` のチェックリスト（完了したものだけ `[x]`）
  - `docs/adr/` の ADR（決定事項・却下案・理由）
  - 差分と実行したテスト結果を報告する。

## 3. アーキテクチャの要点（違反禁止）

- **Canonical Ontology IR** が実行エンジンの入力。
  - IR は各 loader（owl_loader / yaml_loader / schema_loader）が**自身の原本から生成**する。全方式が同じハードコード定義を返すのは禁止。
  - IR は Pydantic / JSON Schema（`ontology/ir.schema.json`）で型検証。未知の guard/effect ID、参照切れ、欠損、循環依存は起動時に拒否。
  - source provenance（ファイル・DDL・原本 hash）は保持するが比較 hash からは除外。
  - 方式固有の追加表現は extension として分離し、黙って捨てずに報告する。
- **ガードは登録済みの型付き関数のみ**。オントロジー定義に任意の Python / SQL / シェルを埋め込まない・評価しない。
- **fail closed**: 未登録 rule、必要情報が不明（OWL のオープンワールドで事実がない等）、未検証 spec hash の場合は拒否する。
- **GraphQL に直接 CRUD mutation を出さない**。Mutation は `previewAction`（副作用なし）、`executeAction`、管理者用 `resetDemo` のみ。Neo4j GraphQL Library の自動 CRUD は使わない（Strawberry の共通 resolver）。
- preview は読み取り専用であり、更新許可の証明にはならない。実行時に必ず再検証する。
- 実行 actor はサーバ側で解決し、入力の actorId を信用しない。実行 actor と配置される Person は別概念。
- AI Agent（実行時）の出力は信頼せず Pydantic で検証。LLM に SQL/Cypher・DB 認証情報を渡さない。人間の確認前に書込みを許可しない。LLM なしで全デモが動くこと。
- Claude Code（開発エージェント）と実行時 AI Agent は別物。

### Action Gateway とロック規約

- 全書込みは Action Gateway 経由。**直接 DB mutation 禁止**（スクリプト・テスト・UI からも）。seed/reset は別の管理経路に限定し、デモ中は同じロック規約に従う。
- **トランザクション内の実行時検証**: トランザクション外の検証結果だけで更新を許可しない。
- PostgreSQL: 各 schema の単一 `domain_lock` 行を `SELECT ... FOR UPDATE` で獲得してから snapshot を読む。全書込みに適用。DB CHECK / FK / partial UNIQUE を併用。
- Neo4j: `(:DomainLock {id:'procurement'})` に revision increment の明示的書込みでロック獲得 → 読取/検査/更新を同一 write transaction で行う。ロック revision は業務 snapshot hash から除外。
- 1 Action 内の全効果・監査・idempotency 記録は atomic commit。失敗時は全体 rollback。
- 拒否は業務オブジェクトを変更せず監査のみ記録（R10）。例外監査は rollback 後に別 TX で保存。
- requestId は UNIQUE。同一 requestId + 同一 payload は以前の結果を返す、異なる payload は拒否（R11）。expectedVersion 不一致は `STALE_STATE`。
- 外部通知は transactional outbox 経由（MVP はログのみ）。

## 4. 形式検証（Quint）と変更のセット規則

- **schema / オントロジー / Action 契約を変更したら、同じ変更単位で以下も更新する**:
  - `formal/mapping.yaml`（guard/effect ID → Quint operator → Python validator/effect → test ID）
  - `formal/procurement.qnt`（必要なら `formal/tests/`, `formal/mutants/`）
  - 対応する pytest / conformance test
  - 3方式の原本（OWL / YAML / DB schema metadata）の整合
- 契約・モデルが変わったら spec hash / model hash が変わり、再検証が必要。未検証版は明示し、通常デモの書込みを禁止できる設定を用意する。
- Quint は仕様検証・反例生成、runtime は現データに対する事前/事後条件確認。runtime で毎回 model checker を起動する必要はない。
- MVP では Quint と Python は独立に記述し、mapping と conformance test でずれを検出する。自動変換や完全証明を主張しない。
- 非更新変数も次状態へ明示的に引き継ぐ。stutter/no-op を設け、到達性テストで空虚な成功を防ぐ。
- Phase 2 業務条件（R09 等）は別モジュールに分け、MVP の結果に混ぜない。
- Quint CLI のフラグは固定バージョンの `quint --help` / 公式資料で確認してから使う。

### 検証結果の扱い（捏造禁止）

- 結果ステータスを必ず区別する: `PASS_BOUNDED` / `NO_COUNTEREXAMPLE_SAMPLED` / `COUNTEREXAMPLE` / `TIMEOUT` / `ERROR` / `NOT_RUN`。
- checker 起動失敗・タイムアウト・未実行を **PASS にしない**。
- 「反例なし」は指定境界・サンプル内の結果であり、無条件の安全証明ではないと記述する。
- `reports/formal/` に CLI exit code、checker 出力、model hash、fixture hash、境界、seed、ツール version、所要時間、trace を保存する。
- 実行していないコマンドの結果を書かない。測定していない値は「未測定」と書く。

## 5. 失敗の扱い

- 失敗を握りつぶさない（例外の黙殺、`|| true`、テストの skip/xfail による隠蔽、assert の弱体化をしない）。
- テストが落ちたら原因を調べて報告する。期待値を実装に合わせて書き換えるのは仕様根拠がある場合のみ。
- 実行したコマンド、結果、境界、失敗理由、未実装項目を記録・報告する。
- 拒否理由が複数ある場合は安全に評価できる範囲で全 guard の reason code を固定順で返す。

## 6. データ・秘密情報

- **実データ禁止**。全件架空（seed=42、基準週 2027-W01 等の固定日付）。
- 年齢・性別等の保護される属性を使わない。属性は業務上必要な能力・資格・稼働のみ。
- **秘密情報を commit しない**。`.env` は commit せず、`.env.example`（サンプル値のみ）を commit する。
- ポートは原則 127.0.0.1 に bind する。

## 7. 依存とバージョン

- 不要な依存を追加しない。追加時は理由を ADR か PR 説明に書く。
- バージョンを固定する: Python は `uv.lock`、npm は lockfile、Docker は image tag / digest。
- 採用バージョンは実装開始時に公式互換性を確認する（PostgreSQL 17系、Neo4j 5.26 LTS系は初期候補）。

## 8. 必須コマンド

plan.md §13 で定義された Makefile ターゲット。`verify` / `conformance` / `demo` / `benchmark` は未実装で、実行すると非0で終了する。`migrate` / `seed` / `reset` は現在 yaml-pg だけが対象。

| コマンド | 内容 |
|---|---|
| `make up` | docker compose up -d --build |
| `make migrate` | schema / constraints / metadata |
| `make seed` | 6パターン初期化 |
| `make test` | unit + integration |
| `make verify` | Quint 正常モデル + mutants |
| `make conformance` | モデル/実装対応 + 6-way parity |
| `make demo` | 固定デモの実行と結果保存 |
| `make benchmark` | 読み取り/Action の比較測定 |
| `make down` | 停止（volume は保持） |
| `make reset CONFIRM=yes` | 管理者向けの明示的破壊操作。seed し直さない |

- 型 / テスト / format の確認（変更のたびに実行し、結果を報告）:
  - テスト: `make test`（unit + integration。DB が必要）、`make test-unit`（DB 不要）
  - 機能ごと: `scripts/record_test.sh <ラベル> <pytest の引数>`（結果を `tests/results/` に保存）
  - 型・format・lint: 未確定。ADR-0001 で ruff + mypy を提案中（確認が取れるまで導入しない）
  - Quint: `quint typecheck` / `quint test` / `quint run` / `quint verify`（`make verify` から呼ぶ）
  - コマンドが未実装・失敗した場合はその旨を明記し、成功扱いしない。

## 9. ディレクトリ構成（plan.md §12 準拠・予定）

```text
verified_ontology_action_platform/
├── CLAUDE.md / README.md / Makefile / compose.yaml / .env.example / .gitignore / pyproject.toml
├── ontology/      owl/{domain,actions,shapes}.ttl, yaml/{objects,links,actions,policies}.yaml,
│                  schema/{postgres,neo4j}/, ir.schema.json
├── data/          seed/*.json, fixtures/
├── backend/       api/{graphql,auth}, ontology/{ir,owl_loader,yaml_loader,schema_loader},
│                  domain/{entities,guards,effects,actions,snapshot},
│                  services/{action_gateway,matching,optimization,verification},
│                  repositories/{base,postgres,neo4j}, migrations/
├── formal/        procurement.qnt, capacity_demo.qnt, mapping.yaml, tests/, mutants/
├── frontend/      React + TypeScript + Vite
├── scripts/       {seed,reset,verify,replay,benchmark}/
├── tests/         {unit,integration,conformance,e2e}/, results/（テスト実行結果）
├── reports/       {formal,comparison}/
└── docs/          spec/plan.md（正本）, tasks/task.md, adr/, architecture/, demo_scenario/
```

- plan.md §12 はルートに plan.md を置く想定だが、本リポジトリでは `docs/spec/plan.md` に置く。

## 10. ルール ID（参照用）

R01 容量 / R02 適格性 / R03 Task 毎の有効配置は最大1件 / R04 SOD / R05 利益相反なし / R06 自己承認なし / R07 許可された遷移のみ / R08 完了依存を巻き戻さない / R09 金額承認権限（Phase 2、Phase 6 まで未実装と表示）/ R10 拒否は状態不変 / R11 idempotency。
デモシナリオ D01〜D16 は plan.md §15 と `docs/tasks/task.md` を参照。
