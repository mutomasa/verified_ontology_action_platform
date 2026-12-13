# verified_ontology_action_platform

業務オントロジー × Action × Quint 検証デモ（調達業務における人材配置・承認・職務分離）

- 作成日: 2026-12-13

## ステータス

> **Phase 0・1 が完了しています。** 動くのは6構成のうち `yaml-pg`（YAML × PostgreSQL）だけで、Action は `AssignPerson` だけです。
> 操作用の画面と GraphQL API はまだなく、動作はテストで確認します。仕様の正本は [`docs/spec/plan.md`](docs/spec/plan.md) です。

| 項目 | 状態 |
|---|---|
| 現在の Phase | Phase 1 完了、次は Phase 2（Quint） |
| 実装済み | 実行環境、seed、YAML → IR、ガード8種、Action Gateway（PostgreSQL） |
| テスト | 208件成功（unit 156 / integration 52、2026-12-13、`make test`） |
| 形式検証（Quint） | NOT_RUN |
| 6構成の同値性 | 未検証 |
| 性能測定 | 未測定 |

### 既知の制約

- 同じ requestId の再送は、内容が同じでも拒否します。以前の結果を返す処理（R11）、`expectedVersion`、例外の監査記録は Phase 3 で実装します。
- DB の書込み権限は Gateway 専用ロールに分離していません。
- 職務分離の対象ロールなど、仕様に明記のない点は仮の解釈で実装しています（[ADR-0002](docs/adr/0002-yaml-pg-vertical-slice.md)、要確認）。
- 型チェック・lint は未導入です（[ADR-0001](docs/adr/0001-repository-and-toolchain.md) で提案中）。
- 動作確認は Linux / amd64 だけで、arm64 は未確認です。

## 概要

Palantir Foundry Ontology の Object Type / Link Type / Action Type / Submission Criteria / Rules を参考に、業務オントロジーをデータの意味表現だけでなく、**業務操作と状態遷移の契約**として使います。調達案件への人材配置を題材に、AI Agent や UI の提案が業務制約を満たすかを検証し、安全な操作だけを DB に反映します。

### 検証仮説

1. 同じ業務概念・関係・Action を OWL/RDF、独自 YAML、DB スキーマで記述できるか。
2. オントロジー表現と物理ストレージを分離し、共通 Action の意味・許可判定を6構成で一致させられるか。
3. Quint で Action の組合せによる危険な状態遷移（稼働超過、職務分離違反等）を発見できるか。
4. モデルと実装の対応をテストし、実行時検証・トランザクションで不正更新を防止できるか。
5. スキル推論・業務ルールの変更、検索、監査、開発・運用コストで各方式にどのような差が出るか。

### 非目的

- Palantir 製品そのものの再実装
- 実在社員の評価、本番人事システム
- 完全な OWL DL 推論エンジン
- Quint による DB / アプリケーション全体の数学的証明

## 比較する6パターン

GraphQL は DB ではないため、GraphDB は Neo4j とし、PostgreSQL / Neo4j の両方に同一の GraphQL API を公開します。各構成のデータは独立させ、同じ seed から初期化します。

| ID | オントロジー定義 | 格納方式 | 意味の取り出し方 |
|---|---|---|---|
| owl-pg | OWL/RDF Turtle | PostgreSQL | RDFLib + OWL RL + SHACL → IR → SQL |
| owl-neo | OWL/RDF Turtle | Neo4j | RDFLib + OWL RL + SHACL → IR → Cypher |
| yaml-pg | 独自YAML | PostgreSQL | YAML + JSON Schema/Pydantic → IR → SQL |
| yaml-neo | 独自YAML | Neo4j | YAML + JSON Schema/Pydantic → IR → Cypher |
| schema-pg | SQL DDL + COMMENT/metadata | PostgreSQL | pg_catalog / information_schema + metadata → IR |
| schema-neo | Neo4j DDL + schema metadata | Neo4j | SHOW CONSTRAINTS + metadata → IR |

- PostgreSQL は3つの独立 schema（`owl_demo`, `yaml_demo`, `schema_demo`）、Neo4j は3コンテナ（`neo4j-owl`, `neo4j-yaml`, `neo4j-schema`）に分けます。
- MVP は共通物理モデル上で「表現の違い」を比較します。ネイティブ RDF トリプルストアの検索性能を比較したとは主張しません。

## アーキテクチャ

```mermaid
flowchart TD
    UI[React UI / 6構成切替] --> GQL[GraphQL API]
    AG[AI Agent / deterministic planner] --> GQL
    GQL --> Q[Query / Recommendation Service]
    GQL --> GW[Action Gateway]
    OWL[OWL/RDF + SHACL] --> OL[Ontology Loader]
    YML[YAML] --> OL
    DDL[DB Schema + metadata] --> OL
    OL --> IR[Canonical Ontology IR]
    IR --> Q
    IR --> GW
    IR --> GEN[Action contract / model mapping]
    GEN --> QUINT[Quint model + tests]
    QUINT --> MC[Simulation / bounded model checking]
    MC --> TRACE[Counterexample / verification report]
    TRACE --> UI
    TRACE --> CT[Model-based conformance tests]
    GW --> TX[Runtime validation within transaction]
    TX --> REPO[Repository interface]
    REPO --> PG[PostgreSQL: 3 schemas]
    REPO --> NEO[Neo4j: 3 instances]
    TX --> AUDIT[Audit and transactional outbox]
    CT --> GW
```

設計上の要点:

- **Canonical Ontology IR**: 各 loader が自身の原本（OWL / YAML / DDL+metadata）から生成します。全方式が同じハードコード定義を返すことはしません。
- **Action Gateway**: すべての書込みはここを通ります。トランザクション内でロック獲得 → snapshot 読込 → guard 評価 → 効果適用 → 監査 → commit。拒否時は業務状態を変更しません。
- **ガード**は登録済みの型付き関数のみで、定義に任意コードを埋め込みません。情報不足・未登録 rule は拒否します（fail closed）。
- **GraphQL** には直接の CRUD mutation を出さず、`previewAction` / `executeAction` / 管理者用 `resetDemo` のみを提供します。
- AI Agent はなくても全デモが動きます（決定論的 planner）。LLM の出力は Pydantic で検証し、人間の確認前には書き込みません。

## 技術スタック（後続 Phase の予定を含む）

| 層 | 技術 |
|---|---|
| UI | React + TypeScript + Vite、Cytoscape.js |
| API | Python 3.12、FastAPI、Strawberry GraphQL、Pydantic |
| SQL | PostgreSQL 17系（初期候補）、SQLAlchemy 2、psycopg、Alembic |
| GraphDB | Neo4j 5.26 LTS系（初期候補）、公式 Python Driver、Cypher |
| OWL/RDF | RDFLib、owlrl、pySHACL（OWL RL サブセット） |
| YAML | PyYAML safe_load、JSON Schema または Pydantic |
| 最適化 | 決定論的 greedy を先行、OR-Tools CP-SAT（Phase 6） |
| AI Agent | optional Claude Agent SDK / Anthropic API |
| 形式検証 | Quint CLI、Apalache、必要に応じ TLC、Node.js |
| Test | pytest、Hypothesis、Playwright、Quint test |
| Infra | Docker Compose、Makefile、GitHub Actions（任意） |
| Python 管理 | uv（`uv.lock` で固定） |

採用済みのバージョンは Docker の tag + digest と `uv.lock` で固定しています（[ADR-0001](docs/adr/0001-repository-and-toolchain.md)）。

## ディレクトリ構成

plan.md §12 に基づく全体構成です。`ontology/{owl,schema}`、`formal`、`frontend`、`reports`、`backend/api/{graphql,auth}`、Neo4j 関連などは後続 Phase で追加します。

```text
verified_ontology_action_platform/
├── CLAUDE.md
├── README.md
├── Makefile
├── compose.yaml
├── .env.example
├── .gitignore
├── pyproject.toml
├── ontology/
│   ├── owl/{domain,actions,shapes}.ttl
│   ├── yaml/{objects,links,actions,policies}.yaml
│   ├── schema/{postgres,neo4j}/
│   └── ir.schema.json
├── data/{seed,fixtures}/
├── backend/
│   ├── api/{graphql,auth}/
│   ├── ontology/{ir,owl_loader,yaml_loader,schema_loader}/
│   ├── domain/{entities,guards,effects,actions,snapshot}/
│   ├── services/{action_gateway,matching,optimization,verification}/
│   ├── repositories/{base,postgres,neo4j}/
│   └── migrations/
├── formal/
│   ├── procurement.qnt
│   ├── capacity_demo.qnt
│   ├── mapping.yaml
│   ├── tests/
│   └── mutants/
├── frontend/
├── scripts/{seed,reset,verify,replay,benchmark}/
├── tests/{unit,integration,conformance,e2e,results}/
├── reports/{formal,comparison}/
└── docs/
    ├── spec/plan.md        # 仕様の正本
    ├── tasks/task.md       # Phase 別タスク表
    ├── adr/
    ├── architecture/
    └── demo_scenario/
```

## ローカル実行手順

必要なもの: Docker Compose、uv。

```bash
cp .env.example .env
make up           # build して起動し、healthcheck の成功を待つ
make migrate      # schema / 制約を作成（現状 yaml-pg のみ）
make seed         # 空の DB に seed を投入（現状 yaml-pg のみ）
make test         # unit + integration。結果は tests/results/ に保存
make down         # 停止（volume は保持）
```

- DB を使わない単体テストだけなら `make test-unit` を使います。
- 機能ごとに実行して記録するには `scripts/record_test.sh guards tests/unit/test_guards.py` のようにします。
- 統合テストは専用の DB（`procurement_test`）を使うので、`make seed` で入れたデータは変わりません。
- `make seed` は既存データを上書きしません。初期化し直すときは `make reset CONFIRM=yes` で全データを削除してから `make seed` を実行します。
- `make verify` / `conformance` / `demo` / `benchmark` は未実装で、実行するとエラーで終了します。

| service | host port | 状態 |
|---|---|---|
| postgres | 5432 | yaml_demo schema を使用 |
| neo4j-owl | 27474 / 27687 | 起動のみ（Phase 4 で使用） |
| neo4j-yaml | 27475 / 27688 | 起動のみ（Phase 4 で使用） |
| neo4j-schema | 27476 / 27689 | 起動のみ（Phase 4 で使用） |
| backend | 8000 | `/health`、`/ready` のみ |
| frontend | 5173 | Phase 5 で追加 |
| verifier（profile: verify） | 公開なし | Phase 2 で追加 |

ポートは 127.0.0.1 に bind し、`.env` で変更できます。パスワードは `.env` に保存し、commit するのは `.env.example`（サンプル値）だけです。

## デモシナリオ概要

固定デモ用の架空レコード（P001〜P007、タスク T001 = 案件 C001・サプライヤ S001 の RFQ、480分、週 W01）を使います。

| ID | シナリオ | 期待結果 |
|---|---|---|
| D01 | P001 → T001 | APPLIED、2280分、PROPOSED |
| D02 | P002 → T001（初期状態で実行） | CAPACITY_EXCEEDED、業務状態不変 |
| D03 | P003 → T001 | SKILL_INSUFFICIENT |
| D04 | P004 → T001 | CONFLICT_OF_INTEREST |
| D05 | P007 → T001 | PERSON_INACTIVE |
| D06 | P006 を BUYER として配置/完了し、同案件 APPROVAL にも配置 | SOD_CONFLICT |
| D07 | D01 の後、別人を T001 に Assign | TASK_ALREADY_ASSIGNED |
| D08 | 管理者による自身の配置提案の承認 | SELF_APPROVAL |
| D09 | 正常な再配置 / 失敗する再配置 | 正常は旧予約解除+新予約、失敗は旧配置維持 |
| D10 | 2並行リクエストで容量を取り合う | 片方だけ APPLIED、容量上限維持 |
| D11 | 同一 requestId の再送 | 二重書込みなし |
| D12 | Quint 容量ガード削除 / SOD ガード削除 | 不変条件違反の反例を取得 |
| D13 | 6構成で D01〜D12 の対応部分を実行 | 許可/拒否理由と正規化 snapshot が一致 |
| D14 | OWL/YAML/DDL の定義を1箇所変更 | IR 差分、未検証 spec hash、必要なら書込み拒否 |
| D15 | checker 停止 / timeout | ERROR/TIMEOUT 表示、PASS にしない |
| D16 | 依存工程未完了、資格期限切れ、週またぎ | それぞれ明示的に拒否または適格判定 |

MVP の Action は AssignPerson / ApproveAssignment / ReassignPerson / CancelAssignment の4つです。StartTask / CompleteTask / ApproveProcurement と金額承認権限（R09）は Phase 6（任意）まで未実装で、その旨を UI・レポートに表示する予定です。シナリオと実装 Phase・テストの対応は [`docs/tasks/task.md`](docs/tasks/task.md) のトレーサビリティ表を参照してください。

## 形式検証の位置付けと限界

- Quint で業務 Action を状態遷移としてモデル化し、許可された Action の任意の順序で不正状態（稼働超過、SOD 違反、自己承認など）に到達するかを検査します。
- モデル検査は **小規模な有限モデル・固定境界**（例: 3人/2案件/4タスク/1週、steps 5〜8、simulation 1,000 samples から開始）に対するものです。実データ全件の検証と同じではありません。
- **反例が見つからないことは、無条件の安全証明ではありません。** 指定した境界・サンプルの範囲で反例がなかった、という意味に留まります。
- 正常モデル（反例なしを期待）と、ガードを意図的に外した mutant（反例ありを期待）を分けて検査します。
- 結果は `PASS_BOUNDED` / `NO_COUNTEREXAMPLE_SAMPLED` / `COUNTEREXAMPLE` / `TIMEOUT` / `ERROR` / `NOT_RUN` に区別し、checker の起動失敗やタイムアウトを PASS として扱いません。
- Quint モデルと Python 実装は独立に記述し、`formal/mapping.yaml` と conformance test でずれを検出します。自動変換や実装の完全証明は主張しません。
- 実行時は毎回 model checker を起動しません。Quint は仕様検証と反例生成、runtime は現在データに対する事前・事後条件の確認を担います。並行実行の安全性はトランザクションとロック規約、および競合試験で確認します。

## ドキュメント

- [`docs/spec/plan.md`](docs/spec/plan.md): 開発計画（**仕様の正本**）
- [`docs/tasks/task.md`](docs/tasks/task.md): Phase 0〜6 のタスク表、D01〜D16 トレーサビリティ、Definition of Done
- [`CLAUDE.md`](CLAUDE.md): Claude Code 向け開発指示書
- `docs/adr/`: 設計判断の記録

## データについての注意

- 本プロジェクトのデータは **すべて架空** です（seed=42、基準週 2027-W01 などの固定値で決定論的に生成）。
- 個人名は架空の識別名（Buyer-A など）で、属性は業務上必要な能力・資格・稼働のみです。年齢・性別などの保護される属性は使いません。
- 実在の人材データは一切使いません。秘密情報は commit しません。
