# 業務オントロジー × Action × Quint 検証デモ — 開発計画

- 作成日: 2026-12-12
- 開発ツール: Claude Code
- 対象: 調達業務における人材配置・承認・職務分離
- 成果物: ローカルで再現可能な比較実験用Webアプリケーション
- 本書の位置付け: 実装指示書。掲載コード・スキーマは設計例であり、実行検証済みコードではない。

## 1. 目的と検証仮説

Palantir Foundry Ontologyの Object Type / Link Type / Action Type / Submission Criteria / Rules を参考に、業務オントロジーをデータの意味表現だけでなく、業務操作と状態遷移の契約として利用する。調達案件への人材配置を題材に、AI Agentの提案が業務制約を満たすかを検証し、安全な操作のみをDBに反映する。

検証したい仮説:

1. 同じ業務概念・関係・ActionをOWL/RDF、独自YAML、DBスキーマで記述できるか。
2. オントロジー表現と物理ストレージを分離し、共通Actionの意味・許可判定を6構成で一致させられるか。
3. QuintでActionの組合せによる危険な状態遷移（稼働超過、職務分離違反等）を発見できるか。
4. モデルと実装の対応をテストし、実行時検証・トランザクションで不正更新を防止できるか。
5. スキル推論・業務ルールの変更、検索、監査、開発・運用コストで各方式にどのような差が出るか。

非目的: Palantir製品そのものの再実装、実在社員の評価、本番人事システム、完全なOWL DL推論エンジン、QuintによるDB/アプリケーション全体の数学的証明。

## 2. 比較する6パターン

GraphQLはDBではないため、GraphDBはNeo4jとし、PostgreSQL/Neo4jの両方に同一のGraphQL APIを公開する。各構成のデータは独立させ、同じseedから初期化する。ここではDBスキーマ方式を、SQL DDLまたはNeo4jの制約・ノード/リレーションのスキーマと意味メタデータを組み合わせた方式と定義する。

| ID | オントロジー定義 | 格納方式 | 意味の取り出し方 |
|---|---|---|---|
| owl-pg | OWL/RDF Turtle | PostgreSQL | RDFLib + OWL RL + SHACL → IR → SQL |
| owl-neo | OWL/RDF Turtle | Neo4j | RDFLib + OWL RL + SHACL → IR → Cypher |
| yaml-pg | 独自YAML | PostgreSQL | YAML + JSON Schema/Pydantic → IR → SQL |
| yaml-neo | 独自YAML | Neo4j | YAML + JSON Schema/Pydantic → IR → Cypher |
| schema-pg | SQL DDL + COMMENT/metadata | PostgreSQL | pg_catalog / information_schema + metadata → IR |
| schema-neo | Neo4j DDL + schema metadata | Neo4j | SHOW CONSTRAINTS + metadata → IR |

### 2.1 実験の分離

- PostgreSQLは3つの独立schema（owl_demo, yaml_demo, schema_demo）を使用する。
- Neo4j CommunityではマルチDBを前提としない。PoCでは3コンテナ（neo4j-owl, neo4j-yaml, neo4j-schema）に分け、同じDBバージョンと設定を使う。必要ならprofileで順次起動。
- 各パターンは同一のcanonical IDと初期スナップショット、独立したaction logを持つ。
- OWL/RDF方式のTBox/ABox/SHACL原本も保存する。PostgreSQLではontology_artifactにTurtleとSHA-256を格納し、Neo4jではOntologyArtifactノードに保存する。業務インスタンスは同じ正規化テーブル/プロパティグラフに投影し、出力をRDFに再構成して同値性を確認する。
- YAML方式も原本を保存する。DBスキーマ方式はDDL、カタログ情報、意味メタデータを保存/取得する。
- MVPは共通物理モデル上で「表現の違い」を比較する。ネイティブRDFトリプルストアの検索性能を比較したとは主張しない。必要なら追加実験としてPostgreSQLのtriple(s,p,o,...)テーブルやRDFグラフ投影、Apache Jena Fuseki等を追加する。
- スキル上位下位推論などはOWL RLの推論結果をIRへ取り込む。YAML/DB方式は等価な明示ルールで再現する。推論前の表現力と、正規化後の動作一致を別評価とする。

## 3. アーキテクチャ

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

### 3.1 技術スタック（提案）

| 層 | 技術 |
|---|---|
| UI | React + TypeScript + Vite、Cytoscape.js（グラフ可視化） |
| API | Python 3.12、FastAPI、Strawberry GraphQL、Pydantic |
| SQL | PostgreSQL 17系を初期候補、SQLAlchemy 2、psycopg、Alembic |
| GraphDB | Neo4j 5.26 LTS系を初期候補、公式Python Driver、Cypher |
| OWL/RDF | RDFLib、owlrl、pySHACL、OWL RLサブセット |
| YAML | PyYAML safe_load、JSON SchemaまたはPydantic |
| 最適化 | OR-Tools CP-SAT（整数制約）、決定論的greedyを先行 |
| AI Agent | optional Claude Agent SDK / Anthropic API、LLMなしでも全デモ実行可 |
| 形式検証 | Quint CLI、Apalache、必要に応じTLC、Node.js |
| Test | pytest、Hypothesis、Playwright、Quint test |
| Infra | Docker Compose、Makefile、GitHub Actions（任意） |

採用バージョンは実装開始時に公式互換性を確認し、Docker image tag/digest、Python lockfile、npm lockfileで固定する。Quint CLIのインストール方法・オプションは固定バージョンの公式資料と--helpを優先。Neo4j GraphQL Libraryは代替候補であり、本案ではStrawberryの共通resolverを利用し、6方式共通のAction Gatewayを迂回する自動CRUD mutationを公開しない。

## 4. 調達業務ドメイン

### 4.1 業務の流れ

購買依頼 → 要件確認 → サプライヤ探索/RFQ → 見積評価 → 価格交渉 → 契約・発注承認 → 納期管理 → 検収・完了。

PoCでは調達案件をProcurementCase、配置対象となる工程をTaskとする。人材配置の担当者選定と、同一案件の担当者・承認者・検収者の職務分離を扱う。

| 工程 | 必要スキル | 標準担当ロール |
|---|---|---|
| REQUIREMENTS | REQUIREMENT_ANALYSIS | BUYER |
| RFQ | SOURCING, RFQ | BUYER |
| EVALUATION | QUOTE_EVALUATION | BUYER |
| NEGOTIATION | NEGOTIATION | BUYER |
| CONTRACT_REVIEW | CONTRACT_REVIEW | LEGAL |
| APPROVAL | APPROVAL | APPROVER |
| DELIVERY | DELIVERY_MANAGEMENT | BUYER |
| INSPECTION | INSPECTION | INSPECTOR |

### 4.2 Object Type

| Object | 主な属性 |
|---|---|
| Person | id, name, departmentId, active, capacityMinutesPerWeek |
| Skill | id, name, parentSkillId |
| PersonSkill | personId, skillId, level(1–5), validUntilWeek |
| Role | id, name |
| PersonRole | personId, roleId |
| Department | id, name |
| ProcurementCase | id, category, amountJPY, supplierId, status, requesterId |
| Supplier | id, name, riskLevel |
| Task | id, caseId, stage, status, week, workloadMinutes, requiredRole, priority |
| SkillRequirement | taskId, skillId, minLevel |
| TaskDependency | taskId, predecessorId |
| Assignment | id, taskId, personId, status, createdBy, approvedBy, version |
| ConflictOfInterest | personId, supplierId, active |
| Actor | id, personId(optional), roleIds（操作主体。配置される人と区別） |
| ActionLog | requestId, patternId, actionType, actorId, inputs, result, reasons, pre/postHash, specHash, timestamp |

### 4.3 Link Type

```mermaid
erDiagram
    DEPARTMENT ||--o{ PERSON : contains
    PERSON ||--o{ PERSON_SKILL : has
    SKILL ||--o{ PERSON_SKILL : identifies
    PERSON ||--o{ PERSON_ROLE : holds
    ROLE ||--o{ PERSON_ROLE : identifies
    PROCUREMENT_CASE ||--o{ TASK : consists_of
    SUPPLIER ||--o{ PROCUREMENT_CASE : supplies
    TASK ||--o{ SKILL_REQUIREMENT : requires
    SKILL ||--o{ SKILL_REQUIREMENT : identifies
    PERSON ||--o{ ASSIGNMENT : assigned_to
    TASK ||--o{ ASSIGNMENT : has_history
    PERSON ||--o{ CONFLICT_OF_INTEREST : declares
    SUPPLIER ||--o{ CONFLICT_OF_INTEREST : concerns
```

SKILLの上下位関係、TASKの工程依存関係も実装する。Assignmentは履歴を持つ独立オブジェクト。各Taskに有効なAssignment（PROPOSED/CONFIRMED）は最大1件。取消・完了済みは履歴として保持する。

## 5. 擬似データ

### 5.1 データセット

全件架空のデータ。seed=42、基準週=2027-W01など固定日付を用い、再実行時の結果を一致させる。個人名は架空の識別名、属性は業務上必要な能力・資格・稼働のみとし、年齢・性別等の保護される属性は使わない。

| データ | 標準件数 |
|---|---:|
| 人材 | 30 |
| 部署 | 4 |
| スキル | 16 |
| ロール | 5（BUYER, LEGAL, APPROVER, INSPECTOR, MANAGER） |
| サプライヤ | 12 |
| 調達案件 | 12 |
| 調達タスク | 96（8工程×12案件） |
| 配置 | 初期10件程度、全制約を満たす状態 |
| 利益相反 | 5件程度 |

週ごとの稼働上限を整数分で保持する（例: 2400分=40時間）。要員のスキル有効期限も計画週で判定する。標準データセットとは別に、検証器用の小規模fixture（3〜5人、2案件、4〜6タスク、1〜2週）と境界条件専用fixtureを用意。

### 5.2 固定デモ用レコード

| ID | 名前 | ロール | スキル例 | 週上限 | 既存負荷 | 条件 |
|---|---|---|---|---:|---:|---|
| P001 | Buyer-A | BUYER | SOURCING:4, RFQ:4 | 2400 | 1800 | 正常候補 |
| P002 | Buyer-B | BUYER | SOURCING:5, RFQ:5 | 2400 | 2220 | 稼働超過候補 |
| P003 | Buyer-C | BUYER | SOURCING:2, RFQ:2 | 2400 | 600 | スキル不足 |
| P004 | Buyer-D | BUYER | SOURCING:5, RFQ:5 | 2400 | 600 | S001との利益相反 |
| P005 | Approver-A | APPROVER | APPROVAL:4 | 2400 | 0 | 承認候補 |
| P006 | DualRole-A | BUYER, APPROVER | SOURCING:4, RFQ:4, APPROVAL:4 | 2400 | 0 | 職務分離テスト |
| P007 | Inactive-A | BUYER | SOURCING:5, RFQ:5 | 2400 | 0 | active=false |

T001は案件C001・サプライヤS001のRFQ、必要スキルSOURCING/RFQ各3、480分、週W01とする。既存負荷は別タスクの有効Assignmentから計算し、単なる独立した固定数値を正としない。T001の依存工程は完了済みfixtureとする。P001は2280分となるため配置可能、P002は2700分のため不可。配置結果は案件金額に依存しないが、承認権限は別規則で評価する。

### 5.3 データファイル

`data/seed/{persons,skills,person_skills,roles,person_roles,departments,suppliers,cases,tasks,requirements,dependencies,assignments,conflicts,actors}.json` を生成する。OWL ABox TTL、YAMLインスタンス例、SQL INSERT、Cypher seedは同一のfixtureから生成する。正規化・sortしたsnapshot hashを6構成で照合する。

## 6. オントロジー定義方式

### 6.1 共通中間表現（Ontology IR）

IRは実行エンジンの入力。表現ごとの読み取り結果から生成するものであり、全方式が同じハードコード済み定義を返してはならない。ID、型、必須/多重度、関係の方向、スキル階層、Actionの対象、型付きパラメータ、ガードID、効果IDを正規化する。source provenance（ファイル・DDL・原本hash）を保持し、比較hashからは除外する。

```yaml
objects:
  Person:
    key: id
    properties:
      id: {type: string, required: true}
      active: {type: boolean, required: true}
  Task:
    key: id
links:
  HAS_SKILL:
    from: Person
    to: Skill
    cardinality: many_to_many
actions:
  AssignPerson:
    target: Task
    parameters:
      taskId: {type: objectRef, objectType: Task}
      personId: {type: objectRef, objectType: Person}
    authorizedRoles: [MANAGER]
    guards: [PERSON_ACTIVE, ROLE_MATCH, SKILL_MATCH, CAPACITY_OK,
             NO_COI, NO_SOD_CONFLICT, TASK_ASSIGNABLE, DEPENDENCIES_DONE]
    effects: [CREATE_PROPOSED_ASSIGNMENT, APPEND_AUDIT]
```

これは抜粋。IR全体はPydantic/JSON Schemaで型検証。未知のguard/effect ID、参照先、欠損値、循環依存は起動時に拒否する。ガードに任意Python/SQL/シェルを埋め込まず、登録済みの型付き関数を呼ぶ。

### 6.2 OWL/RDF

`ontology/owl/domain.ttl`, `actions.ttl`, `shapes.ttl` を作成する。Objectはowl:Class、Linkはowl:ObjectProperty、属性はowl:DatatypeProperty、Actionは独自語彙の個体として表現する。OWL自体に業務Actionの実行意味論が備わっているわけではないため、独自語彙とAction registryを結合する。

```turtle
@prefix ex: <https://example.org/procurement#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:Person a owl:Class .
ex:Task a owl:Class .
ex:ActionType a owl:Class .
ex:hasSkill a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Skill .
ex:active a owl:DatatypeProperty ; rdfs:domain ex:Person ; rdfs:range xsd:boolean .
ex:AssignPerson a ex:ActionType ;
    ex:targetType ex:Task ;
    ex:guard ex:PersonActive, ex:SkillMatch, ex:CapacityOK ;
    ex:effect ex:CreateProposedAssignment .
```

上記は語彙の抜粋で、実装では全パラメータ、guard/effectを定義する。OWLのオープンワールド仮定では事実がないことを偽と断定できない。必須項目やデータ形状はSHACLで検証し、業務Actionは閉世界のsnapshotに対して必要情報が不明なら拒否（fail closed）。OWL RL推論の範囲外は未対応として明記する。

### 6.3 独自YAML

`ontology/yaml/{objects,links,actions,policies}.yaml` を作成する。IRの例とほぼ同形の人間可読なDSLを用いるが、別途parser・schema validationを実装する。`schemaVersion`必須、重複キー拒否、enum/参照チェック、読み込み時の型検証を行う。YAML単体には推論器も状態遷移の意味論もないので、スキル継承やガードは明示実装する。

### 6.4 DBスキーマ

PostgreSQL: `person`, `skill`, `person_skill`, `person_role`, `task`, `assignment` 等のテーブル、FK、UNIQUE、CHECK。Action定義は `ontology_action`, `ontology_action_parameter`, `ontology_action_guard`, `ontology_action_effect` に格納。`ontology_object`, `ontology_link` に意味名、対象、方向、多重度、物理列へのmappingを記述する。catalogから物理型と参照整合性を取得し、metadataとの不一致を拒否する。

Neo4j: `(:Person)-[:HAS_SKILL {level, validUntilWeek}]->(:Skill)`、`(:Task)-[:REQUIRES {minLevel}]->(:Skill)`、`(:Person)-[:HAS_ASSIGNMENT]->(:Assignment)-[:FOR_TASK]->(:Task)` 等。Actionは `(:ActionType)-[:HAS_GUARD]->(:Guard)`、`[:HAS_EFFECT]`、`[:TARGETS]->(:ObjectType)` で表す。Object/Link metadataには許容型・多重度・必須属性を記述。Communityで利用可能な制約のみを前提とし、未サポートの制約はruntime validatorで担保する。DBスキーマだけでは業務意味論やActionの意図は表現できないことも評価する。

### 6.5 同値性の検証

- IRの正規化hash一致（共通サブセット内）。
- 同じsnapshotへのQuery結果・推論結果・Actionの許可/拒否・reason code・事後状態の一致。
- 各方式固有の追加表現はextensionとして分離し、黙って捨てずに報告する。
- 意図的にYAMLのguard、OWLのLink、DB metadataのrequired属性を変更し、IR差分が検出されることを試す。

## 7. Action設計

| Action | 実行主体 | 事前条件（概要） | 効果 |
|---|---|---|---|
| AssignPerson | MANAGER | 有効人材、ロール/スキル/期限、稼働、利益相反、職務分離、工程依存、未配置 | PROPOSEDを作成、稼働予約 |
| ApproveAssignment | MANAGER | PROPOSED、自己承認不可、すべての配置条件を再評価 | CONFIRMEDに遷移 |
| ReassignPerson | MANAGER | 旧配置有効、未着手、旧予約を除外した新配置が適格 | 旧配置CANCELLED、新配置PROPOSEDを同一TXで作成 |
| CancelAssignment | MANAGER | PROPOSEDまたは未着手CONFIRMED | CANCELLED、稼働解放 |
| StartTask | 担当者 | CONFIRMED、本人、依存完了 | Task IN_PROGRESS |
| CompleteTask | 担当者 | IN_PROGRESS、本人、承認工程では権限・SODを再確認 | Task DONE、Assignment COMPLETED |
| ApproveProcurement | APPROVER | APPROVAL工程のCONFIRMED担当、依存完了、金額権限、SOD、本人 | 案件承認状態更新、工程完了 |

PoC第一段階はAssignPerson/ReassignPerson/CancelAssignment/ApproveAssignmentの4つ。後続3つはPhase 2。承認者自身が購買依頼者・見積評価担当・価格交渉担当になっていないことと、配置提案者が自己承認しないことは別ルールとして扱う。案件のSOD判定対象は、現行有効配置に加えて当該案件で完了した実績担当者を含む（取消済み未着手配置は除く）。

### 7.1 ルールと不変条件

| ID | 業務条件 | Quintの検査対象 |
|---|---|---|
| R01 | 各週の配置負荷が人材上限以下 | CapacityInvariant |
| R02 | 有効配置に必要スキル・有効期限・ロールが揃う | EligibilityInvariant |
| R03 | Taskごとの有効配置は最大1件 | UniqueAssignmentInvariant |
| R04 | 同一案件のBUYER/APPROVER、BUYER/INSPECTOR等は規定に従い分離 | SegregationOfDutiesInvariant |
| R05 | サプライヤとの利益相反がない | NoConflictInvariant |
| R06 | 自己承認がない | ApprovalSeparationInvariant |
| R07 | 許可されたステータス遷移のみ | StatusInvariant + 遷移テスト/履歴変数 |
| R08 | 完了した依存工程を巻き戻さない | DependencyInvariant |
| R09 | 金額に応じた承認権限を持つ | ApprovalLimitInvariant（Phase 2） |
| R10 | 許可なし・拒否Actionは業務状態を変えない | RejectionPreservesState（テスト） |
| R11 | 同一requestIdは同じ結果、二重実行されない | Idempotency（runtime統合テスト、必要ならモデル化） |

稼働はPoCでは週次計画・実績の合計を表す。PROPOSED/CONFIRMEDおよび当該週のCOMPLETEDを負荷として計上し、完了によって同じ週の実績負荷が消えないようにする。CANCELLEDのみ予約解除。再配置は未着手に限定。スキル・人材・容量・利益相反・依存などの基礎データはMVPでは固定。将来変更Actionを導入するなら再検証/既存配置解除などを明示し、不変条件を維持する。

## 8. Quintによる形式検証

### 8.1 何を検証するか

QuintはDBクエリ言語ではなく、状態変数・初期状態・状態遷移・不変条件を記述する仕様言語。業務Actionを遷移としてモデル化し、許可されたActionの任意の順序で不正状態に到達するかを検査する。モデル検査は小規模な有限モデル/固定境界に対して実施する。実データ全件の検証と同一ではない。

```mermaid
flowchart LR
    ONT[Ontology Action Contract] --> MAP[Guard / Effect mapping]
    MAP --> Q[Quint state transition model]
    Q --> SIM[quint run]
    Q --> VER[quint verify]
    Q --> TEST[quint test]
    SIM --> REP[Counterexample / report]
    VER --> REP
    TEST --> REP
    MAP --> RT[Python runtime validator]
    REP --> CT[Replay / conformance test]
    CT --> RT
    RT --> DB[Transactional DB update]
```

### 8.2 モデルの構成

- `formal/procurement.qnt`: 有限集合Persons, Tasks, Weeks, Actors, Cases、定数skills/roles/capacity/workload/conflict/dependencies等。変数assignments, taskStatus, approvalHistory等。
- `init`: 制約を満たす初期状態。空状態と実際の小規模fixtureの両方をテスト。
- `assignPerson`, `approveAssignment`, `reassignPerson`, `cancelAssignment`: 各Actionのguardと状態変化。非更新変数も明示的に次状態へ引き継ぐ。
- `step`: nondetで主体・人材・Taskを選択し、Actionを実行する。全Actionが無効な状態も許容するため、stutter/no-opを設ける。到達性テストで、正しいActionが一度も実行されない空虚な成功を防ぐ。
- `invariant`: 8つ以上の業務不変条件。MVPで未実装のPhase 2条件は別モジュールに分け、結果に混ぜない。
- `formal/tests/*.qnt`: 正常系、境界値、複数Actionの組合せ、拒否（guard false）のテスト。
- `formal/mutants/*.qnt`: 容量チェックやSODガードを意図的に外した負例。通常モデルと同じ不変条件を使い、反例が得られることを確認する。

### 8.3 Quintの最小仕様例（教育用・本番モデルとは別）

```quint
module capacityDemo {
  var used: int
  val capacity = 2400
  val effort = 480

  action init = used' = 1800

  action assignPerson = all {
    used + effort <= capacity,
    used' = used + effort,
  }

  action idle = used' = used
  action step = any {
    assignPerson,
    idle,
  }

  invariant capacityInvariant = used >= 0 and used <= capacity
}
```

初期1800分に480分を加えて2280分になる。さらに同じ負荷の配置を許せば2760分となるためguardで拒否する。負例モデルではguardを削除し、2回の配置で反例が出ることを期待する。この最小例は容量の概念説明のみで、Task重複・人材ごとのMap・SOD等は完全モデルで扱う。Quintの `'` は次状態の変数を意味する。

### 8.4 CLIと検証結果の保存

固定バージョンのCLIで以下のコマンド形を確認する（フラグは `quint --help` / 各subcommandのhelpに合わせる）。

```bash
quint typecheck formal/procurement.qnt
quint test formal/procurement.qnt
quint run formal/procurement.qnt --max-samples=1000 --max-steps=20
quint verify formal/procurement.qnt --max-steps=8
```

- `typecheck`: 型の整合性。`test`: 期待する具体的遷移。`run`: サンプリングによる反例探索。`verify`: Apalacheを用いる有限境界内のモデル検査（CLIのbackend設定を固定）。
- 最初は3人/2案件/4タスク/1週・境界5〜8から開始。時間と状態規模を測定し拡張する。シミュレーションは1,000 samplesを初期値とする。
- 正常モデルで反例なし、mutantで反例ありを別々にCI検査。反例なしは無条件の安全証明ではない。
- PASS_BOUNDED, NO_COUNTEREXAMPLE_SAMPLED, COUNTEREXAMPLE, TIMEOUT, ERROR, NOT_RUN を区別。CLI exit code、checker出力、model hash、fixture hash、境界、seed、ツールversion、所要時間、traceを `reports/formal/` に保存する。
- UIでは反例を状態列として表示し、どのAction・不変条件で失敗したかを解説する。checker起動失敗・タイムアウトをPASSにしない。
- traceのITF/JSON出力は固定版の機能を確認して変換。モデル状態をcanonical snapshotへ写像し、実装に対するReplayテストを生成する。

### 8.5 形式モデルと実装の対応

`formal/mapping.yaml` で guard/effect ID → Quint operator → Python validator/effect → test ID の対応を記録する。MVPではQuintとPythonの実装を独立に記述し、対応表・conformance testでずれを検出する。自動変換や実装の完全証明を主張しない。

- モデルの各状態/Actionに対し、Python純粋関数 `evaluate_action(snapshot, actor, command)` の許可判定・reason codeと事後snapshotを照合。
- 同じtraceを6構成で再生し、DB snapshotを比較する。
- 拒否遷移はモデルのguard falseと実装のREJECTEDを対応させ、業務状態が変化しないことを確認（監査記録は別扱い）。
- runtimeは毎回Quint model checkerを起動する必要はない。Quintは仕様検証/反例生成、runtimeは現在データに対する事前・事後条件の確認を行う。
- 追加オプションとして固定小規模snapshotをQuint形式へ出力し、提案Actionを一段階検査するデモを用意してもよい。ただしこれだけで並行実行の安全性を保証しない。
- オントロジー/Action契約・Quintモデルが変更されたらhashを変え、再検証する。未登録ruleはfail closed、検証済みでない版を明示し、通常デモの書込みを禁止する設定を用意。

## 9. Action Gatewayとデータ整合性

```mermaid
sequenceDiagram
    participant A as UI / Agent
    participant G as GraphQL Action Gateway
    participant V as Runtime Validator
    participant D as DB transaction
    A->>G: executeAction(pattern, requestId, params, version)
    G->>G: Authenticate / authorize / validate input
    G->>D: Begin TX / acquire pattern write lock
    G->>D: Load current snapshot + idempotency record
    G->>V: Evaluate guards / candidate post-state
    alt Rejected
        V-->>G: reason codes
        G->>D: record rejection (no business mutation)
        G->>D: commit rejection record
        G-->>A: REJECTED
    else Allowed
        G->>D: Apply effects / verify postconditions
        G->>D: Append audit and commit
        G-->>A: APPLIED
    end
```

1. 認証済みactorをサーバ側で解決し、入力のactorIdを信用しない。ローカルPoCの認証は固定demo tokenでよい。実行actorと配置されるPersonは別。
2. Action registry / IRに基づき、型、参照、権限、guardを確認。previewは読み取り専用であって更新許可の証明にはならない。
3. PostgreSQL: 各schemaに単一の `domain_lock` 行を設置し、`SELECT ... FOR UPDATE` で書込みを直列化してからsnapshotを読む。READ COMMITTED下でもこの規約を全書込みに適用。DB CHECK/FK/partial UNIQUEを併用する。規模拡大時に人材/週、案件、Task単位へロックを細分化し、SERIALIZABLE/retryを検討。
4. Neo4j: 各インスタンスに `(:DomainLock {id:'procurement'})` を設け、明示的な書込み（revision increment）でロック獲得後に読み取り/検査/更新を同一write transactionで行う。トランザクションの挙動を競合試験で確認。ロックrevisionは業務snapshot hashから除く。
5. 1 Action内の全効果・監査・idempotency記録はatomic commit。失敗時は全体rollback。拒否は業務オブジェクトを変更せず監査のみ記録。例外監査はrollback後に別TXで保存（業務更新と成功監査が分離されないこと）。外部通知はtransactional outboxから行う（MVPはログのみ）。
6. requestIdにはUNIQUE制約。同じrequestId+同じpayloadは以前の結果を返す。異なるpayloadなら拒否。期待versionが異なる場合はSTALE_STATEとし、再提案する。
7. DB書込み権限はGateway専用。seed/resetは別の管理経路に限定し、デモ中は同じロック規約に従う。GraphQLには直接更新mutationを提供しない。
8. 競合試験: 残り600分の人材に480分の異なる2タスクを同時配置し、片方だけ成功すること。重複task・並行再配置・同一requestIdも検証。

## 10. 人材マッチング・AI Agent

### 10.1 推奨と制約検証の分離

候補検索 → hard constraintsで除外 → score計算 → 最適化 → Action proposal → preview → human confirmation → 実行時再検証 → commit。

Hard constraints: スキル/ロール/資格期限/稼働/利益相反/SOD/工程依存。Soft constraints: スキル適合度、稼働バランス、調達カテゴリ経験（追加する場合は擬似属性）、優先度。soft scoreによってhard constraintを破らない。

MVP: 決定論的なscoreで上位候補を出す。例: skillFit 0.5 + capacityHeadroom 0.3 + priorityFit 0.2（全項0〜1で正規化。priorityFitはタスク優先度と候補の経験適合を定義し、未定義なら省略・再正規化）。同点はpersonId順。全体最適化はOR-Tools CP-SATで二値変数 x[p,t] を使い、週別capacity、タスク一意、案件内SOD、既存配置を制約とする。配置不能は明示的にunassignedを許し、優先度の高いタスクへの配置と適合scoreを整数目的関数で最適化する。

AI AgentはGraphQL tool（またはMCP read-only tool）で情報を取得し、ActionProposal JSONを出す。LLMの出力は信頼せずPydanticで検証。MVPはLLMなしで成立し、Claude連携は後付け可能。LLMにSQL/CypherやDB認証情報を渡さず、人間の確認前に書込みを許可しない。Claude Codeは開発エージェントであり、実行時AI Agentとは別。

## 11. API / UI

### 11.1 GraphQL共通契約

```graphql
query Candidates($pattern: Pattern!, $taskId: ID!) {
  candidates(pattern: $pattern, taskId: $taskId) {
    personId score eligible reasonCodes projectedLoadMinutes
  }
}
mutation Assign($input: ActionInput!) {
  executeAction(input: $input) {
    requestId status reasonCodes preStateHash postStateHash specHash
  }
}
```

Query: `ontology(pattern)`, `persons(pattern)`, `tasks(pattern)`, `assignments(pattern)`, `candidates(pattern, taskId)`, `actionHistory(pattern)`, `verificationReports`, `counterexample(reportId)`。
Mutation: `previewAction(input)`（副作用なし）、`executeAction(input)`、管理者用 `resetDemo(pattern)`（通常実行経路から分離）。Patternは6値enum。ActionInputはpattern, actionType, requestId, taskId等の型付き入力、expectedVersionを含む。必要ならAction別inputを定義。REST `/health` と `/ready` を用意。

### 11.2 画面

- Dashboard: 6パターン選択、案件・業務工程・配置件数、稼働率。
- Ontology Explorer: Object/Link/Actionのグラフ、OWL/YAML/DDLの原本タブ、IR比較・推論結果。
- Assignment Workbench: Task選択、候補ランキング、全候補の許可/拒否理由、稼働ゲージ、preview、実行ボタン。
- Formal Verification: Quintコード、検証範囲、モデルhash、正常モデル/欠陥モデルの検証結果、反例のstep再生。
- Action Audit: actor、Action入力、guard別結果、before/after、時刻、requestId。
- Comparison: 6方式の同値性、性能、表現力、開発/運用工数。実測値と未測定を明確に分離。

## 12. リポジトリ構成

```text
procurement-ontology-demo/
├── plan.md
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
├── tests/{unit,integration,conformance,e2e}/
├── reports/{formal,comparison}/
└── docs/{adr,architecture,demo_scenario}/
```

## 13. Docker Compose / ローカル実行

| service | host port（提案） | 目的 |
|---|---|---|
| postgres | 5432 | 3 schema |
| neo4j-owl | 7474 / 7687 | OWL方式 |
| neo4j-yaml | 7475 / 7688 | YAML方式 |
| neo4j-schema | 7476 / 7689 | DBスキーマ方式 |
| backend | 8000 | GraphQL API |
| frontend | 5173 | React UI |
| verifier (profile: verify) | 公開なし | Node/Quint/モデルチェッカー |

DBはnamed volume、healthcheck、初期化scriptを用意。コンテナ内部のNeo4j portは7474/7687を使用する。パスワードは `.env` に保存し、サンプルのみcommit。ポートは原則127.0.0.1にbind。Apple Silicon/arm64で公式イメージとモデルチェッカーが利用できるか確認し、必要に応じQuintをホストで実行。3 Neo4j同時起動が重い場合はCompose profileで順次起動する。比較レポートには実行条件を記録する。

```bash
cp .env.example .env
make up           # docker compose up -d --build
make migrate      # schema/constraints/metadata
make seed         # 6パターン初期化
make test         # unit + integration
make verify       # Quint normal model + negative mutants
make conformance  # model/implementation + 6-way parity
make demo         # 固定デモの実行と結果保存
make benchmark    # 読み取り/Actionの比較測定
make down         # volumeは保持
```

`make reset` は明示的な破壊操作として管理者向けに分離し、デフォルトでseedし直さない。上記コマンドは実装すべき契約であり、現時点で存在するものではない。

## 14. Claude Codeへの開発タスク

目安: 10〜15開発日（1人のPoC。Quint経験、検証範囲、環境により変動）。Phaseごとにcommitし、受入基準を満たしてから次へ進む。UIより先に縦切りの検証を成立させる。

| Phase | タスク | 受入基準 |
|---|---|---|
| 0 (0.5日) | repo初期化、依存固定、Compose、CLAUDE.md、ADR | healthcheck成功、再現手順あり |
| 1 (1〜2日) | canonical domain/seed、YAML→IR、PG repo、AssignPerson | 正常/不正候補が判定でき、TXで更新 |
| 2 (2〜3日) | Quint capacity→複数人材・SOD・4 Action、mutants | 正常bounded verify、負例反例、到達性テスト |
| 3 (1〜2日) | conformance、競合・監査・idempotency、GraphQL | trace replay一致、二重配置/容量超過なし |
| 4 (2〜3日) | OWL/SHACL、DB schema loader、Neo4j repo、6構成 | IR/snapshot/action parity、metadata差分検知 |
| 5 (1〜2日) | UI、候補ランキング、検証結果・反例の表示 | 固定デモシナリオ完走 |
| 6 (1〜2日) | Phase 2業務Action（任意）、OR-Tools、LLM連携、benchmark | 追加機能のtest、測定報告、README |

Phase 0〜5をMVPの必須範囲とする。Phase 6はMVP完了後に優先順位を相談する。承認工程の金額ルールはPhase 6まで未実装であることをUI/レポートに表示。

### Claude Code初回プロンプト

```text
plan.mdを読み、Phase 0〜1の実装計画を具体的なファイル・テスト単位に分けてください。
既存repoがある場合は破壊的変更をせず、依存バージョンと環境を確認してください。
まずYAML × PostgreSQLの縦切りを構築し、seedとAssignPersonの正常/異常系をテストしてください。
その後Quintの小規模モデル・mutant・反例テストを作り、Python runtime validatorとの対応を確認してください。
6方式は共通のIRとAction contractを使いつつ、各loaderは自身の原本から定義を取得してください。
すべての書込みはAction Gatewayを経由し、トランザクション外の検証だけで更新を許可しないでください。
検証結果を捏造せず、実行したコマンド、結果、境界、失敗理由、未実装項目を記録してください。
Phase完了ごとにREADME、チェックリスト、ADRを更新し、差分とテスト結果を提示してください。
```

`CLAUDE.md`には、Plan First、test first、schema変更とformal mapping更新をセットにすること、失敗を握りつぶさない、直接DB mutation禁止、実データ禁止、秘密情報commit禁止、不要な依存追加禁止、型/テスト/formatの必須コマンドを明記する。Quint公式のClaude Code向けskillが固定版で利用可能なら導入する（公式getting-started参照）。

## 15. デモシナリオ / 受入テスト

| ID | シナリオ | 期待結果 |
|---|---|---|
| D01 | P001 → T001 | APPLIED、2280分、PROPOSED |
| D02 | P002 → T001（初期状態で実行） | CAPACITY_EXCEEDED、業務状態不変 |
| D03 | P003 → T001 | SKILL_INSUFFICIENT |
| D04 | P004 → T001 | CONFLICT_OF_INTEREST |
| D05 | P007 → T001 | PERSON_INACTIVE |
| D06 | P006をBUYERとして配置/完了し、同案件APPROVALにも配置 | SOD_CONFLICT（Phase 2の完了実績も確認） |
| D07 | D01の後、別人をT001にAssign | TASK_ALREADY_ASSIGNED |
| D08 | 管理者による自身の配置提案の承認 | SELF_APPROVAL |
| D09 | 正常な再配置 / 失敗する再配置 | 正常は旧予約解除+新予約、失敗は旧配置維持 |
| D10 | 2並行リクエストで容量を取り合う | 片方だけAPPLIED、容量上限維持 |
| D11 | 同一requestIdの再送 | 二重書込みなし |
| D12 | Quint容量ガード削除 / SODガード削除 | 不変条件違反の反例を取得 |
| D13 | 6構成でD01〜D12の対応部分を実行 | 許可/拒否理由と正規化snapshotが一致 |
| D14 | OWL/YAML/DDLの定義を1箇所変更 | IR差分、未検証spec hash、必要なら書込み拒否 |
| D15 | checker停止/timeout | ERROR/TIMEOUT表示、PASSにしない |
| D16 | 依存工程未完了、資格期限切れ、週またぎ | それぞれ明示的に拒否または適格判定 |

各テストは独立fixture、または前提となるAction列を明記し、偶然前のテストで埋まったTaskに拒否されないようにする。拒否理由が複数ある場合は全guardを安全に評価できる範囲で返し、順序は固定する。

## 16. 比較評価

| 評価軸 | OWL/RDF | 独自YAML | DBスキーマ |
|---|---|---|---|
| 意味表現・標準化 | OWL/RDF標準、推論が可能 | 独自の語彙・規約 | DB構造に強い、意味はmetadata補完 |
| 人間による編集 | 学習コストあり | 読み書きしやすい仮説 | DB開発者向け |
| Action記述 | 独自語彙で拡張 | DSLで自然に表現 | metadata tables/nodes |
| データ制約 | SHACL等 | schema + runtime | DB制約 + runtime |
| 変更影響 | 推論とmappingの再評価 | DSL互換性・参照検証 | migration・互換性 |
| Quint連携 | IR経由 | IR経由 | IR経由 |

上表は設計段階の予想。最終判断は以下の測定による。

- 正しさ: golden fixtureで許可/拒否の一致率100%、正規化snapshot一致100%、mutant反例検出。
- 推論: 上位スキルの導出、必須情報欠落の扱い、未対応語彙の検出。
- 性能: 候補検索、2〜3 hopの関係探索、Action preview/commit、seed/load、IR compileのp50/p95。warmup後100回など同条件で測定、件数・index・CPU・メモリ・同時実行数を記録。小規模fixtureと拡張fixture（300人/120案件等）を区別。
- 変更容易性: スキル追加、SODルール追加、オブジェクト属性追加、変更ファイル数/実工数/テスト修正数を測る。
- 形式検証: 境界、状態サイズ、所要時間、反例の解釈しやすさ。6方式で同一Quintモデルを使う場合、形式検証速度は表現ごとの優劣ではなく共有結果として扱う。
- 運用: DBコンテナの資源、障害復旧、監査、Git差分、DDL migration、原本管理。

## 17. Definition of Done

- [ ] Docker環境でデータを初期化し、6パターンを選択して動作できる。
- [ ] 3方式のloaderが独立して原本を読み取り、IR/物理DBマッピングを検証する。
- [ ] 4つのMVP Actionと権限・業務ルールを実装する。
- [ ] Quintで正常モデルを指定境界内で検査し、欠陥モデルの反例を実際に出力する。
- [ ] 形式モデルとruntimeの対応、6構成の同値性、競合/rollback/idempotencyをテストする。
- [ ] UIで提案、拒否理由、Action履歴、反例を表示する。
- [ ] 実測レポートと既知の制約をREADMEに記載する。未測定は未測定と表示する。
- [ ] 一切の実在人材データを使用しない。秘密情報をcommitしない。

## 18. 参考資料（公式）

- Palantir Action Types: https://www.palantir.com/docs/foundry/action-types/overview/
- Palantir Rules: https://www.palantir.com/docs/foundry/action-types/rules/
- Palantir Submission Criteria: https://www.palantir.com/docs/foundry/action-types/submission-criteria/
- Palantir Consistency and Isolation: https://www.palantir.com/docs/foundry/action-types/consistency-guarantees/
- Quint CLI: https://quint.sh/docs/quint
- Quint Getting Started: https://quint.sh/docs/getting-started
- Quint Checking Properties: https://quint.sh/docs/checking-properties
- Neo4j GraphQL Library: https://neo4j.com/docs/graphql/current/
- W3C SHACL: https://www.w3.org/TR/shacl/

## 19. 次の拡張候補

- Action契約からQuint/Python検証コードを生成する型付きDSL（生成器自身の検証が必要）。
- データ変更Action、並行実行の形式モデル、複数案件の週次計画、承認権限/予算の詳細化。
- Databricks/外部業務システムのデータ接続、GraphRAG、MCPによるOntology検索とAction提案。
- Actionのdry-run sandbox、what-ifシナリオ、最適化による配置差分の一括実行（全体のatomicityを設計）。
- 業務オントロジーの版管理・意味差分、検証結果とActionのprovenanceを結びつけるガバナンス基盤。
