# 输入、规则与输出契约 v0.2

## 1. 输入 JSON

顶层对象含 records（必需，非空数组）、pairs（必需，可空）、cases（可选）、required_scope_fields（可选）。示例见 examples/synthetic-input.json。样本 JSON 不含金标准；金标准单独传递。

每条 records：
- record_id：唯一非空字符串。source_type：web/expert 等业务标识；source_id、url、source_excerpt、source_date、revision_info、value_raw、unit_raw 等来源字段建议提供并保留。
- entity、metric_definition、period、market_scope.region/product/channel/coverage、measurement_basis、value_nature：已规范化非空字符串（默认必需口径）。非适用字段可在预处理阶段经确认统一写成明确的 canonical 标签，例如 not_applicable；未知使用 null 或 unknown，不得将未知标成不适用。canonical 标签需由团队冻结。
- value_norm：精确十进制字符串或整数（推荐字符串）；unit_norm：统一计量单位字符串。由上游按已确认规则转换；本原型不执行自动换算。不得把区间、约数或无依据的估算精度转换为精确值。精确等值比较，不引入任意容差；对于无法按精确点值比较的记录，value_norm 应为 null。
- required_scope_fields 可添加适用的规范化字段路径（例如 price_basis、scenario），不得删除默认口径；本版本全样本使用相同字段集，异质指标需用明确不适用标记或按冻结契约分批运行。比较字段必须是规范化字符串，不接收未解析对象。
- pairs 项为 pair_id、record_a、record_b，正式实验应提供 scenario（S1 或 S2；缺失时评价归入 UNSPECIFIED）。pairs 显式指定评价对象；不自动把未标注的任意两条记录当作金标准。
- cases 项为 case_id、record_ids（非空唯一 ID 列表），用于多记录案例输出。

预处理共同输入不应包含由金标准生成的事实组 ID 或关系标签；字段抽取正确性另行测试。URL 精确比较冻结字符串，不隐式去参数；所有模式使用相同冻结 value_norm/unit_norm，不使用原值替代缺失值。区间、舍入和跨币种比较未实现；必要时标记未知。实际/估算的可比性由冻结的指标语义决定，不由本脚本假定。

## 2. 输出 JSON

包含 rule_version、input_sha256、required_scope_fields、results。每模式 results 元素包含 mode、method_id（A0/A1/A2）、elapsed_ms、pairs、groups、cases、ungrouped_record_ids。
- pairs：pair_id、record_a/b、predicted_label、same_group（根据实际分组判断，非直接从标签推导）、group_a/b、reason、review_required、evidence。保留来源 ID、URL、出处、版本/修订等现有输入证据字段。
- groups：group_id（按模式和分组键生成稳定哈希）、record_ids、candidate_values、status、selected_value（始终 null）、review_required。状态为 single_value / unresolved_conflict / incomparable_values / insufficient_value。single_value 也不表示已审核或正式可用。
- cases：指定案例内各记录的组 ID 及组内记录列表、未归组记录，便于检查传递合并和来源遗漏；组状态以整个输入批次为范围，案例内外的组成员都保留。
- ungrouped_record_ids：缺分组条件的记录；不删除原始数据。
- 基线 URL 可以把不同口径或不可比单位错误归组；这些是待评估的基线缺陷，保留不修正。Value 基线不检测同口径异值。Composite 分组以完整口径与规范化单位为键，缺失有效点值也不进入组。对不同规范化单位不自行推定同口径可比性，返回 UNCERTAIN。

## 3. 评价

金标准 JSON 含 pairs 数组，每项 pair_id、gold_label（DUPLICATE/CONFLICT/DIFFERENT_SCOPE/UNCERTAIN）；必须与预测 pair_id 精确对应。evaluate.py 计算四分类混淆矩阵、各标签 precision/recall/F1、Macro-F1（仅平均金标准有样本的类别；所有方法使用相同类别集合，同时报告参与类数）、误合并率（DIFFERENT_SCOPE/UNCERTAIN 中 same_group=true）、漏分组率（DUPLICATE/CONFLICT 中 same_group=false）、冲突 Precision/Recall、不确定召回和复核比例。未定义指标为 null；不舍弃失败/不确定样本。若金标准存在同一事实组但不同单位不可比等情形，须按实验协议先明确口径与标签。输出总体与按 scenario 分项指标、不同口径/信息不足误合并率、错例、预测及金标准 SHA256；真实/合成分层、组级复核、解释质量和人工分钟数由 D 根据运行记录补充；脚本不伪造人工耗时。

合成样例与测试断言是校准/冒烟测试，不是独立测试集。真实实验的 120 对建议样本、12 个多记录案例和实验二由团队确认及执行。
