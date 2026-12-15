# A09｜B 角色标注说明（annotation-guide）

**角色：** B 样本构造与标注  
**依据：** A09-A 交付包《01-现状分析与问题定义》《02-对照实验设计》、Skill `CONTRACT.md` v0.2  
**版本：** v1.1 · 2026-12-10（CASE-02 补足为 3 条记录并重建冻结文件）  
**样本性质：** 本批为**合成脱敏样本**（`sample_origin=synthetic`），用于正式对照实验的配额填充与难例覆盖；**不是**冒烟测试里的 12 对工具样例，也**尚未**混入真实业务脱敏材料。真实样本接入后须单独分批、重新授权与复核。

---

## 1. 标注目标

为实验一提供：

1. **冻结输入** `sample-input.json`：已规范化的 records、待比较 pairs、多记录 cases；**不含**金标准标签。
2. **独立金标准** `gold-labels.json`：与 `pair_id` 一一对应的四类互斥标签及人工理由。
3. **可读对照表** `sample-set.xlsx`：便于 A 复核、D 确认；不替代上述 JSON 契约。

C 只使用 `sample-input.json`；D 独立持有 `gold-labels.json`。运行对照时不得根据金标准改规则或改单条结果。

---

## 2. 四类互斥标签（金标准）

沿用 A 定义；**每对记录有且仅有一个主标签**。判定顺序：

1. 若存在**已知且影响可比性**的口径差异 → `DIFFERENT_SCOPE`
2. 否则若必要口径或可比数值信息不足 → `UNCERTAIN`
3. 否则必要口径一致且可比点值相同 → `DUPLICATE`
4. 否则必要口径一致且可比点值不同 → `CONFLICT`

| 标签 | 含义 | 处置含义（业务，非本实验自动裁决） |
|---|---|---|
| `DUPLICATE` | 同口径同值 | 同一事实组，保留多来源；区分转载与独立佐证（附加属性，不改主标签） |
| `CONFLICT` | 同口径异值 | 同一事实组，保留候选值与冲突；不自动选真值 |
| `DIFFERENT_SCOPE` | 不同口径 | 独立管理，不合并 |
| `UNCERTAIN` | 信息不足 | 补证或人工复核，不强行合并/拆分 |

附加属性（可写入金标准备注，**不**改变主标签）：`reprint`（疑似转载）、`independent_corroboration`（独立佐证）、`formal_revision`（正式修订线索）、`unit_pre_normalized`（单位已在预处理换算）。

---

## 3. 必要口径与规范化字段

默认必要字段（与 Skill 一致，不得删减）：

- `entity`
- `metric_definition`
- `period`
- `market_scope.region` / `product` / `channel` / `coverage`
- `measurement_basis`
- `value_nature`

数值比较仅使用冻结的 `value_norm`（精确点值字符串）+ `unit_norm`。区间、约数、无依据估算 → `value_norm=null`，通常导致 `UNCERTAIN`（若同时已有明确口径差，仍优先 `DIFFERENT_SCOPE`）。

### 3.1 未知 vs 不适用

| 写法 | 含义 | 匹配行为 |
|---|---|---|
| `null` / `unknown` / `未知` / `待确认` 等 | 未知 | **不得**与另一未知匹配为“相同” |
| `not_applicable` | 经确认该维度不适用 | 可作为明确 canonical 标签参与比较 |

不得把未知写成 `not_applicable`。

### 3.2 主体别名与同义词（关键）

本实验 Skill **不**自动推断同义词。标注规则：

- 已确认同一主体/指标 → 在冻结字段中写成**同一 canonical 字符串**，再标 `DUPLICATE`/`CONFLICT`。
- 名称相近但未确认是否同一对象 → 保留不同字符串或将关键字段标未知，金标准为 `UNCERTAIN`（或已确认不同对象则为 `DIFFERENT_SCOPE`）。
- **禁止**在金标准标 `DUPLICATE` 的同时，让冻结 `entity`/`metric_definition` 仍不一致。

### 3.3 单位换算

换算必须在进入 `sample-input.json` **之前**完成，并写入 `value_norm`/`unit_norm` 与换算说明（`unit_raw`/`value_raw` 保留原文）。无可靠换算依据 → 不填精确 `value_norm`，标 `UNCERTAIN`（或口径已明确不同则 `DIFFERENT_SCOPE`）。

### 3.4 实际 vs 预测

`value_nature` 不同（如 `历史期销量` vs `预测期销量`）且影响可比性 → `DIFFERENT_SCOPE`，即使数值碰巧相同。

---

## 4. 场景与配额

| 场景 | 定义 | 本批配额（对） |
|---|---|---:|
| `S1` | 公开网络—公开网络（两条 `source_type=web`） | 60（四标签各 15） |
| `S2` | 公开网络—专家（一条 web + 一条 expert） | 60（四标签各 15） |

专家记录允许 `url=null`；这是 URL 基线的真实局限，**不得**为迁就 A0 而伪造专家 URL 或删除该类样本。

多记录案例：本批 **12** 个 `cases`，每个 3—5 条记录，覆盖同口径多源冲突、同 URL 不同口径、转载链、正式修订线索、缺字段等。案例用于组级检查；pair 级金标准仍以 `pairs` 为准。

---

## 5. 难例覆盖清单（构造时必须点到）

| 类型 | 期望金标准倾向 | 说明 |
|---|---|---|
| 同 URL、不同地域/产品口径 | `DIFFERENT_SCOPE` | 打击 URL 基线误合并 |
| 同数值、不同地域/渠道/指标 | `DIFFERENT_SCOPE` | 打击数值基线误合并 |
| 同口径、不同数值 | `CONFLICT` | 数值基线无法归组检测冲突 |
| 同口径、同值、不同 URL | `DUPLICATE` | URL 基线易漏分组 |
| 专家无 URL、与网页同口径同/异值 | `DUPLICATE`/`CONFLICT` | URL 基线 → `UNCERTAIN` |
| 期间/地域等必要字段缺失 | `UNCERTAIN` | 除非另侧已构成明确口径差 |
| 零售销量 vs 出货量 | `DIFFERENT_SCOPE` | 指标/度量基础不同 |
| 中国 vs 全球（数值可相同） | `DIFFERENT_SCOPE` | |
| 历史 vs 预测 | `DIFFERENT_SCOPE` | |
| 已预处理的单位换算同值 | `DUPLICATE` | 字段层已统一 `unit_norm` |
| 同源转载同值 | `DUPLICATE` + 属性 `reprint` | 主标签仍为重复 |
| 正式修订异值 | `CONFLICT` + 属性 `formal_revision` | 不自动采信新值 |
| 未确认主体别名 | `UNCERTAIN` | 禁止假装已对齐 |

---

## 6. 标注工作流

1. **B 初标：** 写清每对为何是该标签；`annotation_rationale` 须引用具体字段差异或一致点。  
2. **A 复核：** 复核规则与争议对；修改写入 `gold-labels.json` 的 `review_log`（本批初版可为空，待 A 填）。  
3. **D 确认：** 确认标签足以支持误合并/漏分组/冲突指标；不直接改答案迁就某方法。  
4. **冻结：** 计算 `sample-input.json` SHA256，交 C；金标准仅交 D。

材料不足时标 `UNCERTAIN`，不强行指定关系。

---

## 7. 文件与字段约定

### 7.1 `sample-input.json`

- `sample_kind`: `formal_synthetic_benchmark_v1`（区别于冒烟 `synthetic_smoke_test_not_benchmark`）
- `sample_origin`: `synthetic`
- `annotator`: `B`
- `required_scope_fields`: 使用默认九项
- `records[]`: 见 CONTRACT；建议保留 `value_raw`/`unit_raw`/`source_excerpt`/`source_date`/`revision_info`
- `pairs[]`: `pair_id`, `record_a`, `record_b`, `scenario`（`S1`|`S2`）, `trap_type`（难例类型编码，供分层分析，**方法不可读金标准**；该字段在 input 中仅作样本元数据，不是标签）
- `cases[]`: `case_id`, `record_ids`, `case_note`

说明：`trap_type` 描述构造意图（如 `same_url_diff_region`），**不是** gold_label；评价脚本以 `gold-labels.json` 为准。若团队担心泄漏，C 可在运行前剥离 `trap_type`/`case_note`；本批保留以便 A/D 复核覆盖。

### 7.2 `gold-labels.json`

每项至少：

```json
{
  "pair_id": "S1-DUP-01",
  "gold_label": "DUPLICATE",
  "scenario": "S1",
  "annotation_rationale": "……",
  "annotator": "B",
  "sample_origin": "synthetic",
  "extra_attrs": []
}
```

### 7.3 `sample-set.xlsx` 工作表

| 表 | 内容 |
|---|---|
| `records` | 全部记录宽表 |
| `pairs` | 记录对 + 场景 + trap_type（无金标准列） |
| `gold` | pair_id + gold_label + rationale（仅人审；不交 C 运行） |
| `cases` | 多记录案例 |
| `quota` | 配额达成核对 |

---

## 8. 本批交付状态

| 项 | 状态 |
|---|---|
| 配额 120 对（S1/S2 × 四标签 × 15） | 已达成（合成） |
| ≥12 多记录案例 | 已达成（12） |
| 真实脱敏样本 | **未纳入**；后续授权后另开 `sample_origin=real_anonymized` 批次 |
| A 争议复核 | 待 A |
| 标签冻结哈希 | 见 `README-B交付说明.md` |

标定人默认：`B`。争议样本修改须保留修改记录后再冻结。

---

## 9. 修订记录

| 版本 | 日期 | 变更 | 影响 |
|---|---|---|---|
| v1.0 | 2026-12-10 | 首版 120 对 + 12 案例 | 初标完成 |
| v1.1 | 2026-12-10 | `CASE-02` 由 2 条补足为 3 条（同 URL 的中国 / 全球 / 华东口径），重建 `sample-input.json`、`gold-labels.json`、`sample-set.xlsx` 与 manifest | 记录数 279→280；pair 级标签与配额不变；旧哈希作废，以 `README-B交付说明.md` 中的 v1.1 冻结哈希为准 |
