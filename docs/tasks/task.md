# 開発タスク表（Phase 0〜6）

- 作成日: 2026-12-13
- 正本: [`docs/spec/plan.md`](../spec/plan.md)（本書は plan.md §14 をファイル・テスト単位に分解したもの）
- 関連: [`CLAUDE.md`](../../CLAUDE.md) / [`README.md`](../../README.md)
- ステータス: **Phase 0・1 は受入基準を達成（2026-12-13）。未完了の項目は `[ ]` と注記で示す。次は Phase 2。**

## 凡例・前提

- `- [ ]` 未完了 / `- [x]` 完了。完了の根拠（コマンドと結果）を確認できたものだけ `[x]` にする。
- ファイルパスは plan.md §12 のリポジトリ構成に準拠する。plan.md に明記がなく本書で仮に置いたファイル名には **（案）** を付ける。実装時に変えてよいが、変えたら本書を更新する。
- **Phase 0〜5 が MVP 必須範囲。Phase 6 は任意**（MVP 完了後に優先順位を相談する）。
- 順序: UI より先に縦切り（YAML × PostgreSQL → seed → AssignPerson）を成立させる。
- 各 Phase は test first で進め、受入基準を満たしてから次へ進む。Phase 完了ごとに README・本チェックリスト・ADR（`docs/adr/`）を更新する。
- 用語の注意: plan.md の「Phase 2」には2つの意味がある。
  - **開発 Phase 2**: 本表の Phase 2（Quint モデル）。
  - **業務 Phase 2**: 後続の業務 Action（StartTask / CompleteTask / ApproveProcurement）と R09。開発 Phase 6 で扱う。本書では「業務Phase 2」と書く。
- 目安工数は plan.md §14 の値（1人の PoC、変動あり）。

---

## Phase 0: リポジトリ初期化（目安 0.5日）

**目的**: 依存を固定し、Docker Compose で DB 群が起動・healthcheck に成功する再現可能な土台を作る。

### タスク

- [x] `pyproject.toml` を uv で作成（Python 3.12）し、`uv.lock` を生成（git リポジトリ未作成のため commit は未実施）
- [ ] 採用バージョンの公式互換性確認（PostgreSQL 17系、Neo4j 5.26 LTS系、Quint CLI、Apalache、Node.js）と結果の記録 — DB と Python は完了（ADR-0001）。Apalache / Node.js は Phase 2 で確認
- [ ] `compose.yaml`: postgres(5432) / neo4j-owl(27474/27687) / neo4j-yaml(27475/27688) / neo4j-schema(27476/27689) / backend(8000) は完了。frontend(5173) は Phase 5、verifier(profile: verify) は Phase 2 で追加
  - [x] image tag / digest 固定、named volume、healthcheck、初期化 script、127.0.0.1 bind
  - [x] 3 Neo4j 同時起動が重い場合の Compose profile — 実測で1台約 800MiB のため不要と判断（ADR-0001）
- [x] `.env.example`（サンプル値のみ）、`.gitignore`（`.env` を除外）
- [x] `Makefile`: `up` / `down` / `reset`（管理者向け・デフォルトで seed しない）の実体と、`migrate` / `seed` / `test` / `verify` / `conformance` / `demo` / `benchmark` のターゲット枠（未実装ターゲットは「未実装」と明示して非0終了するなど、成功を装わない）
- [ ] 型チェック / format / lint ツールの選定と ADR 化、`CLAUDE.md` §8 への追記（plan.md に指定なし。選定は要確認） — ADR-0001 に ruff + mypy を提案。確認待ちで未導入
- [x] backend 最小起動と REST `/health`, `/ready`（`backend/api/` 配下、ファイル名は（案））
- [x] `docs/adr/0001-repository-and-toolchain.md`: 技術スタック・バージョン固定方針
- [ ] Apple Silicon/arm64 で公式イメージ・モデルチェッカーが使えるかの確認（必要なら Quint はホスト実行） — DB イメージの arm64 公開は確認済み。実機とモデルチェッカーは未確認
- [ ] Quint 公式の Claude Code 向け skill が固定版で利用可能か確認（可能なら導入） — 開発機に quint プラグインはあるが、固定版との対応は Phase 2 で確認
- [x] `CLAUDE.md` の確認・更新、`README.md` に再現手順を記載

### テスト

- [x] `tests/unit/test_health.py`: `/health`, `/ready` の応答
- [x] `tests/integration/test_compose_health.py`: postgres と 3 Neo4j への接続確認

### 受入基準（plan.md §14）

- [x] healthcheck 成功
- [x] 再現手順あり（README）

関連: —（基盤）

---

## Phase 1: 縦切り YAML × PostgreSQL → AssignPerson（目安 1〜2日）

**目的**: canonical domain と seed を作り、YAML 原本 → IR → PostgreSQL repository → Action Gateway で AssignPerson を正常/異常判定し、トランザクション内で更新する。

### タスク

#### 1-1. canonical domain と seed

- [x] `backend/domain/entities/`: Person, Skill, PersonSkill, Role, PersonRole, Department, ProcurementCase, Supplier, Task, SkillRequirement, TaskDependency, Assignment, ConflictOfInterest, Actor, ActionLog（plan.md §4.2）
- [x] `scripts/seed/`: seed=42、基準週 2027-W01 の決定論的生成器
- [x] `data/seed/{persons,skills,person_skills,roles,person_roles,departments,suppliers,cases,tasks,requirements,dependencies,assignments,conflicts,actors}.json`
  - [x] 標準件数: 人材30 / 部署4 / スキル16 / ロール5 / サプライヤ12 / 案件12 / タスク96 / 初期配置約10（全制約充足）/ 利益相反約5
  - [x] 固定デモ用レコード P001〜P007、T001（C001・S001 の RFQ、SOURCING/RFQ 各3、480分、W01、依存工程は完了済み）
  - [x] 既存負荷は別タスクの有効 Assignment から計算される形で作る（P001=1800, P002=2220 等）
  - [x] 全件架空、保護属性なし
- [x] `data/fixtures/`: 検証器用小規模 fixture（3〜5人、2案件、4〜6タスク、1〜2週）と境界条件専用 fixture
- [x] `backend/domain/snapshot/`: 正規化・sort した snapshot と hash（lock revision・provenance を除外）

#### 1-2. IR と YAML loader

- [x] `ontology/ir.schema.json` と `backend/ontology/ir/`（Pydantic モデル）
- [x] `ontology/yaml/{objects,links,actions,policies}.yaml`（`schemaVersion` 必須）
- [x] `backend/ontology/yaml_loader/`: safe_load、重複キー拒否、enum/参照チェック、型検証、スキル継承を明示ルールで実装
- [x] 起動時拒否: 未知の guard/effect ID、参照切れ、欠損、循環依存
- [x] source provenance 保持（比較 hash から除外）

#### 1-3. ガード・効果・Action 評価

- [x] `backend/domain/guards/`: 登録済み型付き関数として PERSON_ACTIVE, ROLE_MATCH, SKILL_MATCH, CAPACITY_OK, NO_COI, NO_SOD_CONFLICT, TASK_ASSIGNABLE, DEPENDENCIES_DONE
- [x] `backend/domain/effects/`: CREATE_PROPOSED_ASSIGNMENT, APPEND_AUDIT
- [x] `backend/domain/actions/`: 純粋関数 `evaluate_action(snapshot, actor, command)` → 許可/拒否、reason code（固定順、安全な範囲で全 guard 評価）、事後 snapshot
- [x] 稼働計上: PROPOSED/CONFIRMED と当該週 COMPLETED を計上、CANCELLED のみ解除
- [x] reason code（`backend/domain/reasons.py`）: CAPACITY_EXCEEDED, SKILL_INSUFFICIENT, CONFLICT_OF_INTEREST, PERSON_INACTIVE, SOD_CONFLICT, TASK_ALREADY_ASSIGNED ほか

#### 1-4. PostgreSQL repository と Action Gateway

- [x] `backend/migrations/`（Alembic）: yaml_demo schema の正規化テーブル、FK / UNIQUE / CHECK / partial UNIQUE（Task 毎の有効配置1件）、`domain_lock` 行、action log、requestId UNIQUE、原本保存
- [x] `backend/repositories/base/`: Repository インターフェース
- [x] `backend/repositories/postgres/`: snapshot 読込、効果適用、監査追記
- [x] `backend/services/action_gateway/`: actor をサーバ側で解決 → 入力検証 → TX 開始 → `SELECT ... FOR UPDATE` で `domain_lock` 獲得 → snapshot 読込 → 評価 → 効果適用/事後条件確認 → 監査 → commit。拒否時は業務状態を変えず拒否記録のみ（requestId の再利用は一律拒否。R11 は Phase 3）
- [x] `make migrate` / `make seed` / `make test` を yaml-pg について実装

### テスト

- [x] `tests/unit/test_seed_determinism.py`: 再実行で同一 hash
- [x] `tests/unit/test_ir_schema.py`: IR 型検証、未知 ID・参照切れ・循環依存の拒否
- [x] `tests/unit/test_yaml_loader.py`: schemaVersion 欠如・重複キー・enum 違反の拒否
- [x] `tests/unit/test_guards.py`: 各ガードの境界値（2280分可 / 2700分不可、期限切れ、週またぎ）
- [x] `tests/unit/test_evaluate_action_assign.py`: D01〜D05, D07, D16 の純粋関数レベル
- [x] `tests/unit/test_snapshot.py`: 正規化・hash・参照整合性・循環の検出
- [x] `tests/integration/test_pg_schema.py`: IR と列の対応、DB 制約
- [x] `tests/integration/test_pg_repository.py`: seed の往復、上書き拒否、reset、原本保存
- [x] `tests/integration/test_pg_assign_person.py`: TX 内更新、拒否時の状態不変、監査記録、rollback、domain_lock の待機

### 受入基準（plan.md §14）

- [x] 正常/不正候補が判定できる
- [x] TX で更新される

関連ルール: R01, R02, R03, R04（有効配置分）, R05, R08, R10
関連シナリオ: D01, D02, D03, D04, D05, D06（配置分）, D07, D16

---

## Phase 2: Quint モデル（目安 2〜3日）

**目的**: capacity の最小例から始め、複数人材・SOD・4 Action の状態遷移モデルを作り、正常モデルの bounded verify と mutant の反例取得、到達性テストを成立させる。

### タスク

- [ ] Quint CLI / Apalache の固定バージョン確認、`quint --help` で各 subcommand のフラグ確認・記録
- [ ] `formal/capacity_demo.qnt`: plan.md §8.3 の教育用最小例
- [ ] `formal/procurement.qnt`
  - [ ] 有限集合 Persons, Tasks, Weeks, Actors, Cases、定数 skills/roles/capacity/workload/conflict/dependencies
  - [ ] 変数 assignments, taskStatus, approvalHistory 等
  - [ ] `init`: 空状態と小規模 fixture の両方
  - [ ] `assignPerson`, `approveAssignment`, `reassignPerson`, `cancelAssignment`（非更新変数を明示的に引き継ぐ）
  - [ ] `step`: nondet 選択 + stutter/no-op
  - [ ] 不変条件8つ以上: CapacityInvariant, EligibilityInvariant, UniqueAssignmentInvariant, SegregationOfDutiesInvariant, NoConflictInvariant, ApprovalSeparationInvariant, StatusInvariant, DependencyInvariant
  - [ ] 業務Phase 2 条件（ApprovalLimitInvariant 等）は別モジュール（ファイル名は（案））に分け、MVP 結果に混ぜない
- [ ] `formal/tests/*.qnt`: 正常系、境界値、複数 Action の組合せ、拒否（guard false）、到達性
- [ ] `formal/mutants/*.qnt`: 容量ガード削除、SOD ガード削除（同じ不変条件を使用）
- [ ] runtime 側の残り3 Action（ApproveAssignment / ReassignPerson / CancelAssignment）の guard/effect と `evaluate_action` 拡張
  - 注: plan.md §14 はこの配置 Phase を明示していない。§7 で第一段階4 Action、§8.5 の mapping と Phase 3 conformance に必要なため本 Phase に置く案。要確認。
- [ ] `formal/mapping.yaml`: guard/effect ID → Quint operator → Python validator/effect → test ID
- [ ] `backend/services/verification/` と `scripts/verify/`: typecheck / test / run / verify の実行と結果分類
  - [ ] ステータス: PASS_BOUNDED / NO_COUNTEREXAMPLE_SAMPLED / COUNTEREXAMPLE / TIMEOUT / ERROR / NOT_RUN
  - [ ] `reports/formal/` に exit code、checker 出力、model hash、fixture hash、境界、seed、ツール version、所要時間、trace を保存
  - [ ] checker 起動失敗・タイムアウトを PASS にしない
- [ ] 境界: 3人/2案件/4タスク/1週・steps 5〜8 から開始、simulation 1,000 samples。時間と状態規模を測定して記録
- [ ] `make verify`: 正常モデル（反例なし期待）と mutant（反例あり期待）を別々に判定

### テスト

- [ ] `quint typecheck formal/procurement.qnt`
- [ ] `quint test`（`formal/tests/*.qnt`）
- [ ] `quint run ... --max-samples=1000 --max-steps=20`（フラグは固定版で確認）
- [ ] `quint verify ... --max-steps=8`（同上）
- [ ] `tests/unit/test_verification_status.py`（案）: 結果分類（exit code・timeout・起動失敗 → ERROR/TIMEOUT、PASS にならない）
- [ ] `tests/unit/test_mapping_yaml.py`（案）: IR の全 guard/effect ID が mapping.yaml に存在し、参照先 operator / validator / test ID が実在する
- [ ] `tests/unit/test_evaluate_action_approve_reassign_cancel.py`（案）: D08, D09 の純粋関数レベル

### 受入基準（plan.md §14）

- [ ] 正常モデルの bounded verify（指定境界内で反例なし）
- [ ] 負例（mutant）で反例を取得
- [ ] 到達性テスト

関連ルール: R01〜R08（R09 は別モジュール・MVP 外）
関連シナリオ: D08, D09（純粋関数）, D12, D15（結果分類）

---

## Phase 3: conformance・競合・監査・idempotency・GraphQL（目安 1〜2日）

**目的**: Quint trace を実装に再生して一致を確認し、並行実行・監査・idempotency を保証し、GraphQL 共通契約を公開する。

### タスク

- [ ] trace（ITF/JSON、固定版の機能を確認）→ canonical snapshot への写像
- [ ] `scripts/replay/`: trace を `evaluate_action` と Gateway に再生
- [ ] Gateway: requestId UNIQUE、同一 requestId + 同一 payload は以前の結果を返す、異なる payload は拒否、expectedVersion 不一致は STALE_STATE
- [ ] 1 Action の全効果・監査・idempotency 記録を atomic commit、失敗時 rollback、例外監査は rollback 後に別 TX
- [ ] transactional outbox（MVP はログのみ）
- [ ] `backend/api/graphql/`（Strawberry）: Query `ontology`, `persons`, `tasks`, `assignments`, `candidates`, `actionHistory`, `verificationReports`, `counterexample`、Mutation `previewAction`, `executeAction`, 管理者用 `resetDemo`。Pattern は6値 enum
  - [ ] 直接 CRUD mutation を公開しない
- [ ] `backend/api/auth/`: 固定 demo token、actor のサーバ側解決
- [ ] `backend/services/matching/`: 決定論的 score（skillFit 0.5 + capacityHeadroom 0.3 + priorityFit 0.2、同点は personId 順）、hard constraint は score で破らない
- [ ] `make conformance` を yaml-pg について実装

### テスト

- [ ] `tests/conformance/test_trace_replay.py`（案）: モデルの許可判定・reason code・事後 snapshot と実装の一致、guard false ↔ REJECTED かつ業務状態不変
- [ ] `tests/integration/test_concurrency_pg.py`（案）: 残り600分の人材に480分の異なる2タスク同時配置で片方のみ APPLIED、重複 task、並行再配置
- [ ] `tests/integration/test_idempotency.py`（案）: 同一 requestId 再送で二重書込みなし、異なる payload 拒否
- [ ] `tests/integration/test_rollback_audit.py`（案）: 効果途中失敗で全体 rollback、拒否は監査のみ
- [ ] `tests/integration/test_graphql_contract.py`（案）: スキーマに直接 CRUD mutation がない、preview は副作用なし
- [ ] `tests/unit/test_matching_score.py`（案）

### 受入基準（plan.md §14）

- [ ] trace replay 一致
- [ ] 二重配置 / 容量超過なし

関連ルール: R01, R03, R10, R11
関連シナリオ: D09（DB 経由）, D10, D11

---

## Phase 4: OWL/SHACL・DB schema loader・Neo4j・6構成（目安 2〜3日）

**目的**: 残り2方式の loader と Neo4j repository を実装し、6構成で IR / snapshot / Action 結果の同値性と metadata 差分検知を確認する。

### タスク

- [ ] `ontology/owl/{domain,actions,shapes}.ttl`（全パラメータ・guard/effect を定義）
- [ ] `backend/ontology/owl_loader/`: RDFLib + owlrl（OWL RL）+ pySHACL → IR。オープンワールドで不明な情報は fail closed。OWL RL 範囲外は未対応として明記
- [ ] OWL 原本（TBox/ABox/SHACL）の保存: PG は `ontology_artifact`（Turtle + SHA-256）、Neo4j は `OntologyArtifact` ノード。業務インスタンスを RDF に再構成して同値性確認
- [ ] `ontology/schema/postgres/`: DDL + COMMENT、`ontology_object`, `ontology_link`, `ontology_action`, `ontology_action_parameter`, `ontology_action_guard`, `ontology_action_effect`
- [ ] `ontology/schema/neo4j/`: Community で使える制約 + Object/Link/Action metadata ノード（`ActionType`-`HAS_GUARD`/`HAS_EFFECT`/`TARGETS`）
- [ ] `backend/ontology/schema_loader/`: pg_catalog / information_schema + metadata → IR、SHOW CONSTRAINTS + metadata → IR、catalog と metadata の不一致を拒否
- [ ] `backend/repositories/neo4j/`: `DomainLock` の revision increment によるロック、同一 write transaction で読取/検査/更新
- [ ] PG 3 schema（owl_demo / yaml_demo / schema_demo）と Neo4j 3 インスタンスへの migrate / seed（OWL ABox TTL、YAML インスタンス、SQL INSERT、Cypher seed を同一 fixture から生成）
- [ ] 方式固有の追加表現を extension として分離し報告
- [ ] spec hash 変更時の未検証表示と、通常デモ書込み禁止設定
- [ ] `make migrate` / `make seed` / `make conformance` を6構成に拡張

### テスト

- [ ] `tests/unit/test_owl_loader.py`（案）: SHACL 違反拒否、OWL RL によるスキル上位導出、未対応語彙の検出
- [ ] `tests/unit/test_schema_loader.py`（案）: catalog と metadata の不一致拒否
- [ ] `tests/conformance/test_ir_parity.py`（案）: 3方式の IR 正規化 hash 一致（共通サブセット）
- [ ] `tests/conformance/test_six_way_parity.py`（案）: 同じ trace / D01〜D12 対応部分を6構成で実行し、許可/拒否・reason code・正規化 snapshot が一致
- [ ] `tests/conformance/test_ir_diff_detection.py`（案）: YAML の guard、OWL の Link、DB metadata の required 属性を変更して IR 差分・未検証 spec hash を検出
- [ ] `tests/integration/test_concurrency_neo4j.py`（案）: Neo4j での競合試験

### 受入基準（plan.md §14）

- [ ] IR / snapshot / action parity
- [ ] metadata 差分検知

関連ルール: R01〜R08, R10, R11（6構成）
関連シナリオ: D13, D14（D10 の Neo4j 版を含む）

---

## Phase 5: UI・候補ランキング・検証結果表示（目安 1〜2日）

**目的**: React UI で6構成切替、候補ランキングと拒否理由、Action 履歴、検証結果・反例を表示し、固定デモシナリオを完走する。

### タスク

- [ ] `frontend/`（React + TypeScript + Vite、Cytoscape.js）、npm lockfile 固定
- [ ] Dashboard: 6パターン選択、案件・工程・配置件数、稼働率
- [ ] Ontology Explorer: Object/Link/Action グラフ、OWL/YAML/DDL 原本タブ、IR 比較・推論結果
- [ ] Assignment Workbench: Task 選択、候補ランキング、全候補の許可/拒否理由、稼働ゲージ、preview、実行
- [ ] Formal Verification: Quint コード、検証範囲、model hash、正常/欠陥モデル結果、反例の step 再生（どの Action・不変条件で失敗したか）、ERROR/TIMEOUT を PASS と区別表示
- [ ] Action Audit: actor、入力、guard 別結果、before/after、時刻、requestId
- [ ] Comparison: 6方式の同値性・性能・表現力・工数。実測値と「未測定」を分離表示
- [ ] 承認工程の金額ルール（R09）が Phase 6 まで未実装であることを UI に表示
- [ ] `docs/demo_scenario/`: 固定デモ手順（ファイル名は（案））
- [ ] `make demo`: 固定デモの実行と結果保存（保存先は `reports/` 配下、詳細は（案））

### テスト

- [ ] `tests/e2e/test_demo_scenarios.spec.ts`（案、Playwright）: D01〜D16 のうち MVP 対象の画面操作
- [ ] `tests/e2e/test_verification_view.spec.ts`（案）: 反例 step 再生、checker 停止時の ERROR/TIMEOUT 表示（D15）
- [ ] 各テストは独立 fixture または前提 Action 列を明記

### 受入基準（plan.md §14）

- [ ] 固定デモシナリオ完走

関連シナリオ: D01〜D16（MVP 対象部分。D06 の完了実績部分は Phase 6）

---

## Phase 6（任意・MVP 後に優先度相談）: 業務Phase 2 Action・OR-Tools・LLM・benchmark（目安 1〜2日）

**目的**: MVP 後の追加機能。着手前に優先順位を相談する。

### タスク候補

- [ ] 業務Phase 2 Action: StartTask, CompleteTask, ApproveProcurement（Quint 別モジュール、mapping、runtime、テスト）
- [ ] R09 金額承認権限（ApprovalLimitInvariant）
- [ ] D06 の完了実績を含む SOD 判定（取消済み未着手配置は除外）
- [ ] `backend/services/optimization/`: OR-Tools CP-SAT（x[p,t]、週別 capacity、タスク一意、案件内 SOD、既存配置、unassigned 許容）
- [ ] LLM 連携（optional Claude Agent SDK / Anthropic API）: GraphQL / read-only tool で取得、ActionProposal JSON を Pydantic 検証、人間確認前の書込み禁止
- [ ] `scripts/benchmark/`、`make benchmark`: p50/p95、warmup 後100回等、件数・index・CPU・メモリ・同時実行数を記録、小規模/拡張 fixture を区別
- [ ] `reports/comparison/`: 比較レポート（実行条件を記録）

### テスト

- [ ] 追加 Action の pytest / quint test / conformance（ファイル名は着手時に決定）
- [ ] 最適化結果が hard constraint を破らないテスト

### 受入基準（plan.md §14）

- [ ] 追加機能の test
- [ ] 測定報告
- [ ] README 更新

関連ルール: R09、R04（完了実績）
関連シナリオ: D06（完了実績部分）

---

## D01〜D16 トレーサビリティ

テストファイル名はすべて（案）。

| ID | シナリオ | 期待結果 | 実装 Phase | テストファイル（案） | ルール |
|---|---|---|---|---|---|
| D01 | P001 → T001 | APPLIED、2280分、PROPOSED | 1 | tests/unit/test_evaluate_action_assign.py, tests/integration/test_pg_assign_person.py | R01, R02 |
| D02 | P002 → T001（初期状態） | CAPACITY_EXCEEDED、業務状態不変 | 1 | 同上 | R01, R10 |
| D03 | P003 → T001 | SKILL_INSUFFICIENT | 1 | 同上 | R02 |
| D04 | P004 → T001 | CONFLICT_OF_INTEREST | 1 | 同上 | R05 |
| D05 | P007 → T001 | PERSON_INACTIVE | 1 | 同上 | R02 |
| D06 | P006 を BUYER として配置/完了し、同案件 APPROVAL にも配置 | SOD_CONFLICT | 1（配置分）/ 6（完了実績） | tests/unit/test_evaluate_action_assign.py（配置分） | R04 |
| D07 | D01 の後、別人を T001 に Assign | TASK_ALREADY_ASSIGNED | 1 | tests/unit/test_evaluate_action_assign.py | R03 |
| D08 | 管理者が自身の配置提案を承認 | SELF_APPROVAL | 2 | tests/unit/test_evaluate_action_approve_reassign_cancel.py | R06 |
| D09 | 正常 / 失敗する再配置 | 正常は旧予約解除+新予約、失敗は旧配置維持 | 2（純粋関数）/ 3（DB） | 同上, tests/integration/test_rollback_audit.py | R01, R07, R10 |
| D10 | 2並行リクエストで容量を取り合う | 片方だけ APPLIED、上限維持 | 3（PG）/ 4（Neo4j） | tests/integration/test_concurrency_pg.py, tests/integration/test_concurrency_neo4j.py | R01 |
| D11 | 同一 requestId の再送 | 二重書込みなし | 3 | tests/integration/test_idempotency.py | R11 |
| D12 | Quint 容量ガード削除 / SOD ガード削除 | 不変条件違反の反例 | 2 | formal/mutants/*.qnt（make verify） | R01, R04 |
| D13 | 6構成で D01〜D12 の対応部分 | 許可/拒否理由と正規化 snapshot 一致 | 4 | tests/conformance/test_six_way_parity.py | R01〜R08, R10, R11 |
| D14 | OWL/YAML/DDL の定義を1箇所変更 | IR 差分、未検証 spec hash、必要なら書込み拒否 | 4 | tests/conformance/test_ir_diff_detection.py | — |
| D15 | checker 停止 / timeout | ERROR/TIMEOUT 表示、PASS にしない | 2（分類）/ 5（UI） | tests/unit/test_verification_status.py, tests/e2e/test_verification_view.spec.ts | — |
| D16 | 依存未完了、資格期限切れ、週またぎ | 明示的に拒否または適格判定 | 1 | tests/unit/test_guards.py | R02, R08 |

全シナリオは Phase 5 の `tests/e2e/test_demo_scenarios.spec.ts`（案）と `make demo` でも通しで確認する。

---

## Definition of Done（plan.md §17 転記）

- [ ] Docker環境でデータを初期化し、6パターンを選択して動作できる。
- [ ] 3方式のloaderが独立して原本を読み取り、IR/物理DBマッピングを検証する。
- [ ] 4つのMVP Actionと権限・業務ルールを実装する。
- [ ] Quintで正常モデルを指定境界内で検査し、欠陥モデルの反例を実際に出力する。
- [ ] 形式モデルとruntimeの対応、6構成の同値性、競合/rollback/idempotencyをテストする。
- [ ] UIで提案、拒否理由、Action履歴、反例を表示する。
- [ ] 実測レポートと既知の制約をREADMEに記載する。未測定は未測定と表示する。
- [ ] 一切の実在人材データを使用しない。秘密情報をcommitしない。
