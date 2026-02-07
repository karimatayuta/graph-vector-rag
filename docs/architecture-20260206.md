# PowerPoint 情報抽出プロンプト（検索意図対応版）

## 設計思想

**「後からどう検索されるか」から逆算して、何を抽出するかを決める。**

12種の検索意図それぞれに対応するために、従来のオブジェクト構造（位置・グループ・依存）に加えて、
**意味的なエンティティ**（数値、日付、人名、アクション、比較対象など）を抽出しておく。

```
【従来の抽出】
  オブジェクト（図形・テキスト）→ 依存関係 → グループ
  → 「どこにあるか」「何と繋がっているか」には答えられる
  → 「売上目標いくら？」「担当者誰？」には答えにくい

【検索意図対応版】
  オブジェクト → 依存関係 → グループ
       ↓
  意味的エンティティ（Fact, Action, Definition, Comparison...）を抽出
       ↓
  → 「売上目標」Factノード → value: "100億円", スライド3
  → 「〇〇さんが△△を完了する」Actionノード → owner: "〇〇", task: "△△", due: "2024/12"
```

---

## 検索意図 → 必要な抽出情報 マッピング

| # | 意図 | 必要な抽出情報 | 対応ノード/プロパティ |
|---|------|---------------|---------------------|
| 1 | **Locate**（位置特定） | スライド番号、オブジェクトのテキスト、位置 | Slide, Object（既存） |
| 2 | **Definition**（用語確認） | 用語、定義文、定義の文脈 | **Definition**ノード（新設） |
| 3 | **Fact Lookup**（事実検索） | 数値、日付、人名、KPI名、単位 | **Fact**ノード（新設） |
| 4 | **Filter**（条件抽出） | タグ（時期、地域、カテゴリ等） | Object/Groupのtagsプロパティ |
| 5 | **Compare**（比較） | 比較対象A/B、比較軸、差分 | **Comparison**ノード（新設） |
| 6 | **Aggregate**（集計） | カテゴリ、件数、タグ | tagsプロパティ + Cypherで集計 |
| 7 | **Outline**（構造把握） | 章構成、各章の役割、結論 | Slide.role, Group.role（既存拡張） |
| 8 | **Summarize**（要約） | 各スライド/グループの要点 | Slide.summary, Group.summary（新設） |
| 9 | **Insight**（洞察） | グラフの読み取り、示唆、推論 | **Insight**ノード（新設） |
| 10 | **Action Items**（TODO） | タスク、担当者、期限、依存関係 | **Action**ノード（新設） |
| 11 | **Evidence**（根拠引用） | 引用テキスト、出典スライド | Object.quotable_text, EVIDENCE_FORエッジ |
| 12 | **Transform**（再利用） | 全ての上記 + 文脈・トーン | 既存ノード + Slide.tone |

---

## 拡張グラフスキーマ

### 新設ノード

#### Node: Fact

資料内の事実情報（数値、日付、固有名詞など）。

```
ラベル: Fact
追加ラベル: Number | Date | Person | Organization | KPI | Metric | Other

プロパティ:
  fact_id          : String   (例: "s01-fact-001")
  fact_type        : String   (例: "Number")
    選択肢: Number | Date | Person | Organization | KPI | Metric | Location | Other
  name             : String   (例: "売上目標")         ※ 何の数値/日付か
  value            : String   (例: "100億円")         ※ 値そのもの
  raw_text         : String   (例: "2024年度の売上目標は100億円")  ※ 元のテキスト
  unit             : String   (例: "億円")            ※ 単位（あれば）
  time_scope       : String   (例: "2024年度")        ※ 時期（あれば）
  confidence       : String   (例: "high")
```

#### Node: Definition

資料内で定義・説明されている用語。

```
ラベル: Definition

プロパティ:
  definition_id    : String   (例: "s01-def-001")
  term             : String   (例: "North Star Metric")  ※ 用語
  definition_text  : String   (例: "全社で追うべき最重要指標")  ※ 定義文
  context          : String   (例: "この資料では...")    ※ 文脈補足
  confidence       : String   (例: "high")
```

#### Node: Action

タスク、TODO、アクションアイテム。

```
ラベル: Action

プロパティ:
  action_id        : String   (例: "s01-act-001")
  task             : String   (例: "提案書のドラフト作成")
  owner            : String   (例: "田中")             ※ 担当者（あれば）
  due_date         : String   (例: "2024/12/15")       ※ 期限（あれば）
  status           : String   (例: "未着手")           ※ あれば
    選択肢: 未着手 | 進行中 | 完了 | 保留 | 不明
  priority         : String   (例: "高")              ※ あれば
  raw_text         : String   (例: "田中さん: 12/15までに提案書ドラフト")
  confidence       : String   (例: "high")
```

#### Node: Comparison

比較情報（A vs B）。

```
ラベル: Comparison

プロパティ:
  comparison_id    : String   (例: "s01-cmp-001")
  subject_a        : String   (例: "A案")
  subject_b        : String   (例: "B案")
  comparison_axis  : String[] (例: ["コスト", "スピード", "リスク"])  ※ 比較軸
  summary          : String   (例: "A案はコスト優位、B案はスピード優位")
  raw_text         : String   (例: 元のテキスト)
  confidence       : String   (例: "high")
```

#### Node: Insight

グラフや図表からの読み取り・示唆。

```
ラベル: Insight

プロパティ:
  insight_id       : String   (例: "s01-ins-001")
  observation      : String   (例: "売上は前年比20%増加")  ※ 読み取り（事実）
  implication      : String   (例: "成長率は鈍化傾向")    ※ 示唆（解釈）
  source_type      : String   (例: "グラフ")
    選択肢: グラフ | 表 | 図解 | テキスト
  confidence       : String   (例: "medium")
```

---

### 新設エッジ

#### Edge: MENTIONS

Object → Fact/Definition/Action/Comparison/Insight
「このオブジェクトがこのエンティティに言及している」

```
ラベル: MENTIONS
方向:   Object → Fact | Definition | Action | Comparison | Insight
プロパティ:
  mention_type     : String   (例: "primary" | "reference")
    選択肢: primary（このオブジェクトが主たる出典）| reference（参照のみ）
```

#### Edge: EVIDENCE_FOR

Object → Fact/Insight
「このオブジェクトがこの事実/洞察の根拠となっている」

```
ラベル: EVIDENCE_FOR
方向:   Object → Fact | Insight
プロパティ:
  quotable_text    : String   (例: "「売上は前年比20%増」")  ※ 引用可能なテキスト
```

#### Edge: DEPENDS_ON_ACTION

Action → Action
「このアクションは別のアクションの完了に依存する」

```
ラベル: DEPENDS_ON_ACTION
方向:   後続Action → 先行Action
プロパティ:
  dependency_type  : String   (例: "blocking" | "related")
```

---

### 既存ノードへのプロパティ追加

#### Slide（追加プロパティ）

```
  role             : String   (例: "導入")
    選択肢: 表紙 | 目次 | 導入 | 問題提起 | 解決策 | 詳細 | 比較 | 事例 |
            データ | まとめ | 結論 | 付録 | その他
  summary          : String   (例: "本スライドでは2024年度の売上目標を提示")
  key_message      : String   (例: "売上目標100億円を達成するための3施策")
  tone             : String   (例: "説得的")
    選択肢: 説明的 | 説得的 | 報告的 | 提案的 | 警告的 | 中立
  tags             : String[] (例: ["2024年度", "売上", "目標"])
```

#### Group（追加プロパティ）

```
  summary          : String   (例: "入力→処理→出力の3ステップを示す")
  tags             : String[] (例: ["パイプライン", "データ処理"])
```

#### Object（追加プロパティ）

```
  tags             : String[] (例: ["Q4", "日本市場", "リスク"])
  is_conclusion    : Boolean  (例: true)   ※ 結論を述べているか
  is_evidence      : Boolean  (例: true)   ※ 根拠データを含むか
  quotable_text    : String   (例: "「売上目標100億円」")  ※ 引用に適したテキスト
```

---

## LLMへの抽出プロンプト

```markdown
# PowerPoint スライド情報抽出（検索対応版）

## あなたの役割

PowerPointスライド画像から、後からの検索・活用に必要な情報を構造化して抽出します。
**「このデータは後から12種類の検索意図に答えるために使われる」** ことを意識してください。

## 抽出する情報

### STEP 1: 基本構造の抽出

#### 1-1. Slideノード

<slide>
  <slide_id>s{番号:02d}</slide_id>
  <slide_number>{スライド番号}</slide_number>
  <slide_type>{タイトル | 目次 | 本文 | 図解 | 比較 | フロー | 階層 | マトリクス | まとめ | その他}</slide_type>
  <subject>{このスライドの主題を1文で}</subject>
  <role>{表紙 | 目次 | 導入 | 問題提起 | 解決策 | 詳細 | 比較 | 事例 | データ | まとめ | 結論 | 付録 | その他}</role>
  <summary>{このスライドの要約を2〜3文で}</summary>
  <key_message>{このスライドの最重要メッセージを1文で}</key_message>
  <tone>{説明的 | 説得的 | 報告的 | 提案的 | 警告的 | 中立}</tone>
  <tags>{関連するキーワードをカンマ区切りで。時期、地域、カテゴリ、テーマなど}</tags>
  <object_count>{オブジェクト総数}</object_count>
  <group_count>{グループ総数}</group_count>
</slide>

#### 1-2. Groupノード

<group>
  <group_id>s{番号}-grp-{連番:03d}</group_id>
  <group_name>{グループの意味的な名前}</group_name>
  <group_type>{フローステップ群 | 比較カード群 | 階層構造 | ラベル+内容ペア | アイコン+テキストペア | ヘッダー領域 | フッター領域 | コンテンツ領域 | サイドバー領域 | 囲みブロック | マトリクスセル群 | 循環ステップ群 | 自由配置グループ | その他}</group_type>
  <所属オブジェクト>{カンマ区切りでオブジェクトID}</所属オブジェクト>
  <summary>{このグループの要約を1文で}</summary>
  <tags>{関連キーワード}</tags>
  <role>{このグループの役割}</role>
  <position>{9分割位置}</position>
</group>

#### 1-3. Objectノード

<object>
  <object_id>s{番号}-obj-{連番:03d}</object_id>
  <type>{テキストボックス | 図形 | 矢印 | 線 | 画像 | アイコン | 表 | グラフ | その他}</type>
  <is_connector>{true | false}</is_connector>
  <text>{オブジェクト内のテキスト}</text>
  <description>{このオブジェクトの役割・意味を1文で}</description>
  <position>{9分割位置}</position>
  <group_id>{所属グループID}</group_id>
  <role_in_group>{見出し | 本文 | 主要要素 | 補足 | アイコン | データ | コネクタ | 装飾 | 区切り}</role_in_group>
  <tags>{関連キーワード}</tags>
  <is_conclusion>{true | false: 結論を述べているか}</is_conclusion>
  <is_evidence>{true | false: 根拠データを含むか}</is_evidence>
  <quotable_text>{引用に適したテキスト。なければ空}</quotable_text>
</object>

#### 1-4. 依存関係（DEPENDS_ONエッジ）

<depends_on>
  <from>{依存する側のobject_id}</from>
  <to>{依存される側のobject_id}</to>
  <via>{仲介する矢印/線のobject_id。直接接触なら "direct"}</via>
  <relation_type>{前後 | 入出力 | 段階遷移 | 原因→結果 | 条件→帰結 | 根拠→主張 | 問題→解決 | 親子（包含）| 同列（並列）| 主従 | 対比 | 分岐 | 集約 | ラベル付け | 注釈・補足 | 凡例 | 数値根拠}</relation_type>
  <description>{この依存が意味することを1文で}</description>
</depends_on>

---

### STEP 2: 意味的エンティティの抽出

スライド内のテキストや図表から、以下のエンティティを識別・抽出してください。
**「後から『売上目標いくら？』『担当者誰？』と聞かれたら答えられるか？」を常に意識**してください。

#### 2-1. Fact（事実情報）

数値、日付、人名、組織名、KPIなど、事実として引用可能な情報。

<fact>
  <fact_id>s{番号}-fact-{連番:03d}</fact_id>
  <fact_type>{Number | Date | Person | Organization | KPI | Metric | Location | Other}</fact_type>
  <name>{何の数値/日付か。例: "売上目標", "ローンチ日"}</name>
  <value>{値そのもの。例: "100億円", "2024/12/1"}</value>
  <raw_text>{元のテキスト文}</raw_text>
  <unit>{単位。あれば}</unit>
  <time_scope>{対象時期。あれば}</time_scope>
  <source_object_id>{このFactが記載されているオブジェクトID}</source_object_id>
</fact>

**Factとして抽出すべきもの:**
- 金額（売上、予算、コスト）
- 日付・期間（開始日、終了日、期限、Q1〜Q4）
- 人名（担当者、責任者、発表者）
- 組織名（部署、会社、チーム）
- KPI・指標（成長率、達成率、NPS）
- 数量（件数、人数、個数）
- 場所（国、地域、拠点）

#### 2-2. Definition（用語定義）

資料内で定義・説明されている用語や概念。

<definition>
  <definition_id>s{番号}-def-{連番:03d}</definition_id>
  <term>{用語。例: "North Star Metric"}</term>
  <definition_text>{定義文}</definition_text>
  <context>{この資料での文脈・補足}</context>
  <source_object_id>{定義が記載されているオブジェクトID}</source_object_id>
</definition>

**Definitionとして抽出すべきもの:**
- 「〇〇とは」「〇〇の定義」と明示されている用語
- 略語の展開（例: KPI = Key Performance Indicator）
- 資料独自の概念・フレームワーク
- 専門用語の説明

#### 2-3. Action（アクションアイテム）

タスク、TODO、宿題、次のアクション。

<action>
  <action_id>s{番号}-act-{連番:03d}</action_id>
  <task>{タスクの内容}</task>
  <owner>{担当者。不明なら "未定"}</owner>
  <due_date>{期限。不明なら "未定"}</due_date>
  <status>{未着手 | 進行中 | 完了 | 保留 | 不明}</status>
  <priority>{高 | 中 | 低 | 不明}</priority>
  <raw_text>{元のテキスト}</raw_text>
  <source_object_id>{記載されているオブジェクトID}</source_object_id>
  <depends_on_action>{先行する必要があるアクションのaction_id。なければ空}</depends_on_action>
</action>

**Actionとして抽出すべきもの:**
- 「〇〇する」「〇〇を実施」などの動詞を含むタスク記述
- 担当者名 + タスクの組み合わせ
- 「Next Steps」「宿題」「TODO」セクションの内容
- 期限が明示されているもの

#### 2-4. Comparison（比較情報）

A vs B の比較、選択肢の対比。

<comparison>
  <comparison_id>s{番号}-cmp-{連番:03d}</comparison_id>
  <subject_a>{比較対象A}</subject_a>
  <subject_b>{比較対象B}</subject_b>
  <comparison_axis>{比較軸をカンマ区切りで}</comparison_axis>
  <summary>{比較の要約を1文で}</summary>
  <raw_text>{元のテキスト}</raw_text>
  <source_object_ids>{関連するオブジェクトIDをカンマ区切りで}</source_object_ids>
</comparison>

**Comparisonとして抽出すべきもの:**
- 「A案 vs B案」「〇〇と△△の比較」
- メリット/デメリットの対比
- Before/Afterの比較
- 競合比較

#### 2-5. Insight（洞察）

グラフ・図表・データからの読み取り、示唆。

<insight>
  <insight_id>s{番号}-ins-{連番:03d}</insight_id>
  <observation>{読み取り（事実）。例: "売上は前年比20%増加"}</observation>
  <implication>{示唆（解釈）。例: "成長率は鈍化傾向にある"}</implication>
  <source_type>{グラフ | 表 | 図解 | テキスト}</source_type>
  <source_object_id>{元となるオブジェクトID}</source_object_id>
</insight>

**Insightとして抽出すべきもの:**
- グラフから読み取れるトレンド
- 表の数値から導かれる解釈
- 「つまり」「したがって」「これは〜を意味する」等の示唆文
- スライド内で明示されていなくても、図表から合理的に読み取れる内容

---

### STEP 3: 検索対応チェック

抽出完了後、以下の観点で漏れがないか確認してください。

#### Locate対応
□ 全オブジェクトにposition（9分割位置）が付与されている
□ 全オブジェクトのtextが正確に抽出されている

#### Definition対応
□ 資料内で定義されている用語が全てDefinitionノードになっている
□ 略語は展開形も記載されている

#### Fact Lookup対応
□ スライド内の数値（金額、日付、人数等）が全てFactノードになっている
□ 各Factにname（何の数値か）が明記されている
□ 単位と時期スコープが可能な限り付与されている

#### Filter対応
□ 時期に関するタグ（Q1, 2024年度 等）が付与されている
□ 地域・市場に関するタグが付与されている
□ カテゴリ・テーマに関するタグが付与されている

#### Compare対応
□ 比較構造（A vs B）がComparisonノードとして抽出されている
□ 比較軸が明記されている

#### Aggregate対応
□ tagsが十分に付与されており、カテゴリ別の集計が可能
□ 同種のオブジェクトに一貫したタグが付いている

#### Outline対応
□ 各Slideにrole（導入/問題提起/解決策...）が付与されている
□ 各Slideにsummaryが付与されている

#### Summarize対応
□ 各Slideにkey_messageが付与されている
□ 各Groupにsummaryが付与されている

#### Insight対応
□ グラフ・表がある場合、Insightノードが抽出されている
□ observationとimplicationが区別されている

#### Action Items対応
□ タスク・宿題が全てActionノードになっている
□ 担当者・期限が可能な限り付与されている
□ アクション間の依存関係が記載されている

#### Evidence対応
□ is_evidence=trueのオブジェクトがマークされている
□ quotable_textが適切に抽出されている
□ 根拠となるFactにsource_object_idが紐づいている

#### Transform対応
□ Slide.toneが付与されている
□ 各スライドの文脈が把握できる十分な情報がある

---

## 出力フォーマット

以下の順序で出力してください:

1. スライド概要（Slideノード）
2. グループ一覧（Groupノード）
3. オブジェクト一覧（Objectノード）
4. 依存関係一覧（DEPENDS_ONエッジ）
5. Fact一覧
6. Definition一覧
7. Action一覧
8. Comparison一覧
9. Insight一覧
10. 検索対応チェック結果

---

## 出力例

### Slideノード

<slide>
  <slide_id>s01</slide_id>
  <slide_number>1</slide_number>
  <slide_type>フロー</slide_type>
  <subject>2024年度データ処理パイプラインの全体像</subject>
  <role>詳細</role>
  <summary>本スライドはデータ処理パイプラインの3段階（入力→処理→出力）を図解している。各ステップの概要と、データがどのように変換されるかを示す。</summary>
  <key_message>データは入力→処理→出力の3段階で変換され、最終的にCSV/JSON形式で出力される</key_message>
  <tone>説明的</tone>
  <tags>2024年度, データ処理, パイプライン, システム概要</tags>
  <object_count>9</object_count>
  <group_count>4</group_count>
</slide>

### Factノード

<fact>
  <fact_id>s03-fact-001</fact_id>
  <fact_type>Number</fact_type>
  <name>売上目標</name>
  <value>100億円</value>
  <raw_text>2024年度の売上目標は100億円</raw_text>
  <unit>億円</unit>
  <time_scope>2024年度</time_scope>
  <source_object_id>s03-obj-005</source_object_id>
</fact>

<fact>
  <fact_id>s03-fact-002</fact_id>
  <fact_type>Date</fact_type>
  <name>プロダクトローンチ日</name>
  <value>2024/12/1</value>
  <raw_text>新プロダクトは12月1日にローンチ予定</raw_text>
  <unit></unit>
  <time_scope>2024年</time_scope>
  <source_object_id>s03-obj-008</source_object_id>
</fact>

<fact>
  <fact_id>s03-fact-003</fact_id>
  <fact_type>Person</fact_type>
  <name>プロジェクト責任者</name>
  <value>田中太郎</value>
  <raw_text>責任者: 田中太郎</raw_text>
  <unit></unit>
  <time_scope></time_scope>
  <source_object_id>s03-obj-012</source_object_id>
</fact>

### Definitionノード

<definition>
  <definition_id>s02-def-001</definition_id>
  <term>North Star Metric</term>
  <definition_text>全社で追うべき最重要指標。この資料ではMAU（月間アクティブユーザー数）を指す</definition_text>
  <context>経営層向けの報告において、チーム横断で合意した単一指標として使用</context>
  <source_object_id>s02-obj-003</source_object_id>
</definition>

### Actionノード

<action>
  <action_id>s05-act-001</action_id>
  <task>提案書のドラフト作成</task>
  <owner>田中</owner>
  <due_date>2024/12/15</due_date>
  <status>未着手</status>
  <priority>高</priority>
  <raw_text>田中: 12/15までに提案書ドラフト作成</raw_text>
  <source_object_id>s05-obj-010</source_object_id>
  <depends_on_action></depends_on_action>
</action>

<action>
  <action_id>s05-act-002</action_id>
  <task>提案書のレビュー</task>
  <owner>鈴木</owner>
  <due_date>2024/12/20</due_date>
  <status>未着手</status>
  <priority>高</priority>
  <raw_text>鈴木: 12/20までにレビュー完了</raw_text>
  <source_object_id>s05-obj-011</source_object_id>
  <depends_on_action>s05-act-001</depends_on_action>
</action>

### Comparisonノード

<comparison>
  <comparison_id>s04-cmp-001</comparison_id>
  <subject_a>A案（内製）</subject_a>
  <subject_b>B案（外注）</subject_b>
  <comparison_axis>コスト, スピード, 品質管理, リスク</comparison_axis>
  <summary>A案はコストと品質管理で優位だが、B案はスピードで優位。リスクは同等</summary>
  <raw_text>A案とB案の比較表</raw_text>
  <source_object_ids>s04-obj-005, s04-obj-006, s04-obj-007</source_object_ids>
</comparison>

### Insightノード

<insight>
  <insight_id>s06-ins-001</insight_id>
  <observation>売上は2022年から2024年にかけて年平均20%で成長している</observation>
  <implication>成長は継続しているが、2024年の成長率は15%に鈍化しており、新たな成長ドライバーが必要</implication>
  <source_type>グラフ</source_type>
  <source_object_id>s06-obj-003</source_object_id>
</insight>
```

---

## 検索クエリ例（抽出後のCypher）

```cypher
// 1. Locate: 「売上目標」はどこ？
MATCH (f:Fact {name: '売上目標'})<-[:MENTIONS]-(o:Object)-[:ON_SLIDE]->(s:Slide)
RETURN s.slide_number, o.text, o.position, f.value

// 2. Definition: 「North Star」って何？
MATCH (d:Definition)
WHERE d.term CONTAINS 'North Star'
MATCH (d)<-[:MENTIONS]-(o:Object)-[:ON_SLIDE]->(s:Slide)
RETURN d.term, d.definition_text, d.context, s.slide_number

// 3. Fact Lookup: 売上目標いくら？
MATCH (f:Fact {name: '売上目標'})
RETURN f.value, f.time_scope, f.raw_text

// 4. Filter: 2024年Q4に関する箇所だけ
MATCH (o:Object)-[:ON_SLIDE]->(s:Slide)
WHERE '2024年Q4' IN o.tags OR '2024年Q4' IN s.tags
RETURN s.slide_number, o.text

// 5. Compare: A案とB案の違いは？
MATCH (c:Comparison)
WHERE c.subject_a CONTAINS 'A案' OR c.subject_b CONTAINS 'A案'
RETURN c.subject_a, c.subject_b, c.comparison_axis, c.summary

// 6. Aggregate: リスク何件ある？
MATCH (o:Object)
WHERE 'リスク' IN o.tags
RETURN count(o) AS risk_count, collect(o.text) AS risks

// 7. Outline: この資料の構成は？
MATCH (s:Slide)
RETURN s.slide_number, s.role, s.key_message
ORDER BY s.slide_number

// 8. Summarize: 3行でまとめて
MATCH (s:Slide)
RETURN s.slide_number, s.key_message
ORDER BY s.slide_number

// 9. Insight: このグラフから何が言える？
MATCH (i:Insight)<-[:MENTIONS]-(o:Object {type: 'グラフ'})
RETURN o.text, i.observation, i.implication

// 10. Action Items: 宿題と担当者まとめて
MATCH (a:Action)
RETURN a.task, a.owner, a.due_date, a.status, a.priority
ORDER BY a.due_date

// 11. Evidence: 売上20%増の根拠どこ？
MATCH (f:Fact)-[:EVIDENCE_FOR]-(o:Object)-[:ON_SLIDE]->(s:Slide)
WHERE f.value CONTAINS '20%'
RETURN s.slide_number, o.quotable_text, f.raw_text

// 12. Transform: メール文の素材を取得
MATCH (s:Slide)
RETURN s.slide_number, s.key_message, s.summary, s.tone
ORDER BY s.slide_number
```