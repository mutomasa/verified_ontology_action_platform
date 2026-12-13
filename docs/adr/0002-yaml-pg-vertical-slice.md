# ADR-0002: YAML × PostgreSQL 縦切りの設計

- 日付: 2026-12-13
- 状態: 採用。ただし「仕様の解釈」は plan.md に明記がなく、確認待ちの **提案** として実装した。

## 決定

1. **IR の比較 hash（spec hash）**: guards とロールは集合として整列し、順序の違いを無視する。effects は順序を保つ。provenance は除外する。
2. **拒否理由の固定順**: YAML の記載順ではなく `ReasonCode` の定義順とする。権限・入力・参照の不備があるときは、ガードを評価せずその理由だけを返す。
3. **配置 ID は `ASG-<requestId>`**: 評価が決定論的になり、事後 snapshot を予測できる。6構成でも同じ ID になる。
4. **事後条件**: 書込み後に DB を読み直し、予測した snapshot の hash と一致すること、R01 / R03 が成り立つことを確認する。違えば全体を rollback する。
5. **スキル階層**: 実行時に使うのは IR（原本は policies.yaml）。`Skill.parentSkillId` との一致を seed 投入時に検査する。
6. **seed は上書きしない**: 既存データがあれば中止する。削除は `make reset CONFIRM=yes` だけが行う。
7. **統合テストは別 DB（`<POSTGRES_DB>_test`）** を使う。DB が停止していれば skip せず失敗する。
8. **DDL は migration に SQL で書く**。Python 側のテーブル定義との一致はテストで確認する。

## 仕様の解釈（提案・要確認）

| 項目 | 実装した内容 | plan.md の記述 |
|---|---|---|
| SOD の組合せ | BUYER/APPROVER、BUYER/INSPECTOR の2組だけ | R04「等」 |
| 購買依頼者による承認 | 依頼者は自案件の APPROVER になれない（`SOD_CONFLICT`） | §7「別ルールとして扱う」。専用コードはなし |
| スキル期限切れ | `SKILL_EXPIRED` を新設。レベルも不足なら `SKILL_INSUFFICIENT` | D16「明示的に拒否」 |
| スキル継承 | 下位スキルは同じレベルで上位の要件を満たす。逆は不可 | 方向・レベルの記載なし |
| Link として表す対象 | PersonSkill、PersonRole、SkillRequirement、TaskDependency、ConflictOfInterest は IR では Link | §4.2 は Object の表、§6.1 の例は Link |
| 案件の状態 | IN_PROGRESS / APPROVED / CLOSED | 値の記載なし |
| 人材の期限・要件が不明 | `INSUFFICIENT_INFORMATION` で拒否 | fail closed |

## 既知の制約

- requestId の再利用は、payload が同じでも `DuplicateRequestError` で拒否する。以前の結果を返す処理（R11）、`expectedVersion`、例外監査は Phase 3。
- DB の書込み権限を Gateway 専用ロールに分離していない。現在はアプリの規約で担保している。
- demo token は Gateway の部品だけがあり、HTTP / GraphQL にはまだ公開していない（Phase 3）。
