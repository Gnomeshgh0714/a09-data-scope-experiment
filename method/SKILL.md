---
name: a09-data-scope-experiment
description: Run controlled A09 comparisons of URL, value, and composite scope matching for duplicate data, conflicting values, scope differences and insufficient information in web and expert evidence. Use only frozen structured records, preserve provenance and do not resolve conflicts automatically.
---

# A09｜同口径数据识别与冲突分组实验 Skill

## 目标和边界

用同一批已经抽取、规范化的记录运行三个实验模式，输出可追溯的标签、事实组和冲突候选，供 C 执行、D 独立评价。支持公开网络—公开网络、公开网络—专家两种业务场景。只执行实验一的规则层对照；不是采集 Skill，不执行网络搜索，不自动验证来源真实性，不直接修改 OIRF 或生产数据，不实现报告生成/实验二的完整复用系统。

## 执行步骤

1. 阅读 [输入及输出契约](CONTRACT.md)，确认样本授权、冻结输入版本、规范化字段及比较规则。人工金标准单独交 D；不得读取金标准来调整方法。
2. 使用 Python 3.10+（标准库，无需安装依赖）在本 Skill 文件夹内执行：

```sh
python3 scripts/compare.py --input examples/synthetic-input.json --mode all --output a09-demo-result.json
python3 -m unittest discover -s tests -v
```

实际实验将 input 替换为 B 冻结的 JSON，输出保存至经授权的运行目录。mode 可用 url / value / composite / all；输出已存在时程序拒绝覆盖。不要从结果挑选有利样本，不根据金标准临时修正规则。运行前冻结本 Skill 版本、输入文件哈希及归一化配置；输出会记录输入 SHA256、规则版本和耗时。
3. D 独立取得方法输出和金标准后运行：

```sh
python3 scripts/evaluate.py --predictions a09-demo-result.json --gold examples/synthetic-gold.json --output a09-demo-evaluation.json
```

4. 评价脚本直接输出总体和 S1/S2 场景分项指标、错例、预测与金标准哈希；报告每组样本覆盖、混淆矩阵、四标签 P/R/F1、Macro-F1、误合并率、漏分组率和冲突召回；结合原始解释人工记录复核耗时、来源独立性、正式修订及组级错误。零分母为 null/N/A。合成示例仅用于功能验证，不作为方法优越性的证据。

## 三模式

| 模式 | 分组依据 | 组内判定 |
|---|---|---|
| URL | 完全相同、非空的冻结 URL | 可比数值相同为 DUPLICATE，不同为 CONFLICT，无法比较为 UNCERTAIN |
| Value | 冻结规范化单位与精确数值相同 | DUPLICATE；数值不同不归组 |
| Composite | 主体、指标定义、期间、市场范围及明确适用的限定；采用精确规范值比较 | 先判断口径差异和缺失，再判断可比数值；同值 DUPLICATE、异值 CONFLICT |

不归组的 URL/Value 记录对在信息足够时输出 DIFFERENT_SCOPE（仅是基线推断，不等于真实口径）；缺少必要信息输出 UNCERTAIN。Composite 存在已知关键口径差异时输出 DIFFERENT_SCOPE，即使其他字段缺失；否则缺失必要字段、单位不可比或无法比较数值则输出 UNCERTAIN。未知项不匹配未知项。

## 不可违反的规则

- 三模式接收完全相同的输入；URL 和 Value 基线不得额外使用复合口径。
- 不自动推断同义词、换算、币种、舍入容差、预测与实际值是否可比；这些由 B/C 在冻结的预处理契约中明确。不凭来源权威性或数值多数票选值。
- 复合模式组键不含 URL 或数值；规范化单位仅作为可比性隔离条件。缺字段、单位或值不可用的记录不进入已确认组；不靠传递闭包合并。
- 同口径异值保留所有记录和证据，标记未决；即使有 revision_info 也仅传递线索，不自动确认修订。
- 结果中的分组与状态仅为实验候选，不是正式 OIRF 数据、业务审核或事实真伪判断。
- 不向未授权平台发送真实资料；不要把专家身份、客户数据或金标准写入生产日志。只使用经授权的脱敏材料。

## 交接

B 提供冻结输入和独立金标准；C 核对字段、运行三模式及多记录案例、保留原始输出；D 独立评价。当前 v0.2 是规则原型，不包含自由文本抽取、模糊匹配、业务容差、区间值、自动冲突裁决、实验二实现或生产集成。任何规则改动需版本化，在未见样本复验。
