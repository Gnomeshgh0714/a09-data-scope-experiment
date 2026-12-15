# A09 · 同口径数据识别与冲突分组 — 受控对照实验

判断两条跨来源的行业数据是"同一事实"、"同口径冲突"、"不同口径"还是"信息不足"——按来源 URL 去重、按数值去重、按复合口径（主体、指标、期间、地域、产品、渠道等）识别，哪种更准？

本仓库是一个完整的受控对照实验：280 条合成记录、120 个人工标注记录对、12 个多记录案例，在同一批冻结输入上运行三种方法，用同一套金标准独立评价，并附跨章节复用一致性模拟（R0/R1）。

## 主结果（冻结输入 · 2026-12-11）

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/macro-f1-dark.svg">
  <img src="assets/macro-f1-light.svg" alt="三方法 Macro-F1 柱状图：URL 基线 0.162，数值基线 0.324，复合口径 1.000" width="640">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/error-profile-dark.svg">
  <img src="assets/error-profile-light.svg" alt="误差画像三面板：误合并率 URL 1.7% / 数值 60% / 复合 0%；漏分组率 URL 100% / 数值 50% / 复合 0%；冲突召回 URL 0% / 数值 0% / 复合 100%" width="900">
</picture>

| 方法 | Macro-F1 | 误合并 | 漏分组 | 冲突召回 |
|---|---:|---:|---:|---:|
| URL 基线（按链接归组） | 0.162 | 1.7% | 100% | 0% |
| 数值基线（只比数值） | 0.324 | 60% | 50% | 0% |
| **复合口径（先口径后数值）** | **1.000** | 0% | 0% | 100% |

**结论：** URL 可用于定位来源，但不足以单独判定记录属于同一业务事实；数值相同也不代表口径相同；业务口径字段是数值比较的必要前提。

**边界（重要）：** 样本为合成数据，且复合口径方法按其自身规则构造样本——其 1.000 只能说明"流程在构造样本上按预期运行"（字段与标签一致性上界），**不构成真实业务准确率**。真实材料中的字段缺失、主体/指标别名、单位换算、历史修订等情形的验证，见评估报告第六节"下一步"。

## 结论包图表：分场景 · 混淆矩阵 · 复用模拟

数据均取自 `results/comparison-results.xlsx`（场景拆分 / 混淆矩阵 / 跨章节模拟三张工作表）。

**分场景 Macro-F1** — 两种来源组合（公开—公开 / 公开—专家）下结论一致：基线同样失效：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/scenario-split-dark.svg">
  <img src="results/scenario-split-light.svg" alt="分场景 Macro-F1 双面板：S1 下 URL 0.095 / 数值 0.324 / 复合 1.000；S2 下 URL 0.100 / 数值 0.324 / 复合 1.000" width="640">
</picture>

**混淆矩阵** — 基线的错误模式一目了然：URL 基线从不预测 DUPLICATE/CONFLICT（两行全空）；数值基线把 18 对不同口径误判为 DUPLICATE、完全检测不到 CONFLICT；复合口径对角线全对：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/confusion-matrix-dark.svg">
  <img src="results/confusion-matrix-light.svg" alt="三方法 4×4 混淆矩阵热力图：URL 基线预测集中在 DIF/UNC；数值基线 18 对误判为 DUP；复合口径对角线 30/30/30/30" width="1000">
</picture>

**跨章节复用模拟（R0/R1）** — 24 条查询逐条对照：R0（各章独立选数）每条都发布点值，其中 CASE-07/C0260 两章选值不一致（95万 vs 100万）；R1（共享口径与审核状态）仅 3 条发布共享确认值，其余 21 条保留冲突/审核中/口径不足状态，不发布点值：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/reuse-simulation-dark.svg">
  <img src="results/reuse-simulation-light.svg" alt="24 条查询的 R0/R1 结果条带图：R0 全部发布点值（1 条橙色不一致）；R1 仅 3 条绿色发布确认值，其余灰色不发布" width="640">
</picture>

## 目录结构

| 目录 | 内容 |
|---|---|
| `method/` | 实验方法：三模式对照器 `scripts/compare.py`、独立评价器 `scripts/evaluate.py`、输入输出契约 `CONTRACT.md`、12 项单元测试、12 对校准样例 |
| `samples/` | 冻结样本：`sample-input.json`（不含答案）、`gold-labels.json`（金标准）、标注规则 `annotation-guide.md`、可复现生成脚本与只读自检脚本 |
| `results/` | 结论：评估报告、逐对结果表（`comparison-results.xlsx`）、三模式预测 `predictions.json`、评价输出 `evaluation.json`、跨章节复用模拟 `reuse-results.json`、三张结果图表（SVG 明暗两版，数据取自 xlsx） |
| `assets/` | 主结果总览图表（SVG，含明暗两版，随主题切换） |
| `tools/` | 图表生成脚本：从 `results/comparison-results.xlsx` 重新生成 results/ 下六张 SVG（确定性输出，无时间戳） |

## 复现步骤

Python 3.10+，仅标准库（重建样本需 openpyxl）。

```powershell
# 1) 校验冻结样本：哈希、配额、引用与金标准对齐
cd samples
python scripts/verify_package.py

# 2) 在冻结输入上运行三模式（输出已存在时拒绝覆盖）
python ../method/scripts/compare.py --input sample-input.json --mode all --output pred.json

# 3) 用金标准独立评价
python ../method/scripts/evaluate.py --predictions pred.json --gold gold-labels.json --output eval.json

# 4) 方法单元测试（12 项）
cd ../method
python -m unittest discover -s tests -v

# 5) 可选：重新生成 results/ 下的结果图表（需 openpyxl）
cd ..
python tools/make_results_charts.py
```

预测文件记录 `input_sha256` 与 `rule_version`，可追溯运行对象；`sample-input.json` 与 `gold-labels.json` 以 SHA256 冻结（见 `samples/sample-manifest.json`），任何改动必须升版本重建。

## 实验设计要点

四类互斥标签的判定顺序（先口径差、再信息不足、最后才在同口径下比数值）：

```mermaid
flowchart TD
    Q0[两条记录] --> Q1{存在已知且影响可比性的口径差异?}
    Q1 -- 是 --> DIF["DIFFERENT_SCOPE｜不同口径<br/>分开管理，不合并"]
    Q1 -- 否 --> Q2{必要口径或可比数值信息不足?}
    Q2 -- 是 --> UNC["UNCERTAIN｜信息不足<br/>补证或转人工复核，不强行合并"]
    Q2 -- 否 --> Q3{可比数值一致?}
    Q3 -- 是 --> DUP["DUPLICATE｜同口径同值<br/>同一事实组，保留多来源"]
    Q3 -- 否 --> CON["CONFLICT｜同口径异值<br/>同一事实组，保留候选值，人工复核"]
```

- **金标准隔离**：实验运行方只获取输入（并剥离构造意图元数据），金标准由评价方独立持有，运行前不得读取答案调参。
- **公平对照**：三模式接收完全相同的输入；URL/数值基线不得额外使用复合口径；精确点值比较，不做同义词推断、单位换算与舍入容差。
- **不自动裁决**：同口径异值只标记为未决冲突并要求人工复核，永不自动选值；未知不与未知匹配。
- **跨章节复用模拟（R0/R1）**：R0 各章节独立选数出现 1/24 不一致；R1 共享口径与审核状态，未决冲突两侧保留冲突状态、不发布单一点值——机制演示，非业务收益证明。

## 同工作台其他发布

- [report-workbench](https://github.com/Gnomeshgh0714/report-workbench) — 报告工作台调度与元素交付 Skill
- [scenario-depth-element](https://github.com/Gnomeshgh0714/scenario-depth-element) — 场景化应用深度元素
- [industry-cluster-element](https://github.com/Gnomeshgh0714/industry-cluster-element) — 产业集群地图元素
- [interview-gapmap-element](https://github.com/Gnomeshgh0714/interview-gapmap-element) — 专家访谈缺口映射元素

## 去品牌化说明（2026-12-15）

本仓库由内部课题"A09 同口径数据识别与冲突分组"的四人分工交付包（A 方法与实验设计 / B 样本构造与标注 / C 运行 / D 评估）汇总去品牌化而来：机构名与内部称呼已移除。全部数据为合成样本（URL 均为 `example.invalid` 保留域），不含任何真实业务数据或客户信息；实验协议中"运行方不得读取金标准"的隔离要求记录于 `method/CONTRACT.md` 与 `samples/annotation-guide.md`，本公开仓库为最终结论版，故金标准随仓库发布。

## 许可

MIT — 见 [LICENSE](LICENSE)。
