#!/usr/bin/env python3
"""Build A09-B formal synthetic sample-input / gold-labels / xlsx."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

OUT = Path(__file__).resolve().parents[1]
DEFAULT_FIELDS = [
    "entity",
    "metric_definition",
    "period",
    "market_scope.region",
    "market_scope.product",
    "market_scope.channel",
    "market_scope.coverage",
    "measurement_basis",
    "value_nature",
]

LABELS = ("DUPLICATE", "CONFLICT", "DIFFERENT_SCOPE", "UNCERTAIN")
SCENARIOS = ("S1", "S2")


def base_scope(**overrides):
    scope = {
        "entity": "智能音箱市场",
        "metric_definition": "零售销量",
        "period": "2025自然年",
        "market_scope": {
            "region": "中国",
            "product": "智能音箱",
            "channel": "全部渠道",
            "coverage": "全部零售市场",
        },
        "measurement_basis": "零售销量",
        "value_nature": "历史期销量",
        "unit_norm": "件",
    }
    for k, v in overrides.items():
        if k.startswith("market_scope."):
            scope["market_scope"][k.split(".", 1)[1]] = v
        else:
            scope[k] = v
    return scope


def make_record(rid: str, source_type: str, value_norm, *, url=None, extras=None, **scope_overrides):
    sc = base_scope(**scope_overrides)
    rec = {
        **sc,
        "record_id": rid,
        "source_type": source_type,
        "source_id": f"syn-{rid}",
        "url": url,
        "value_norm": value_norm,
        "value_raw": None if value_norm is None else str(value_norm),
        "unit_raw": sc.get("unit_norm"),
        "source_excerpt": extras.get("source_excerpt", "合成样本摘录，仅供 A09 实验") if extras else "合成样本摘录，仅供 A09 实验",
        "source_date": extras.get("source_date", "2026-03-01") if extras else "2026-03-01",
        "revision_info": extras.get("revision_info") if extras else None,
        "sample_origin": "synthetic",
    }
    if extras:
        for k, v in extras.items():
            if k not in ("source_excerpt", "source_date", "revision_info"):
                rec[k] = v
    # drop null revision_info for cleanliness
    if rec.get("revision_info") is None:
        rec.pop("revision_info", None)
    return rec


def pair_meta(pid, a, b, scenario, trap, rationale, label, attrs=None):
    return {
        "pair": {
            "pair_id": pid,
            "record_a": a,
            "record_b": b,
            "scenario": scenario,
            "trap_type": trap,
            "sample_origin": "synthetic",
        },
        "gold": {
            "pair_id": pid,
            "gold_label": label,
            "scenario": scenario,
            "annotation_rationale": rationale,
            "annotator": "B",
            "sample_origin": "synthetic",
            "extra_attrs": attrs or [],
            "review_status": "initial_B",
        },
    }


def web_url(n: int) -> str:
    return f"https://example.invalid/a09/s{n:04d}"


def build():
    records: dict[str, dict] = {}
    pairs_out = []
    gold_out = []
    cases = []
    seq = {"n": 0}

    def rid(prefix="R"):
        seq["n"] += 1
        return f"{prefix}{seq['n']:04d}"

    def add_rec(rec):
        records[rec["record_id"]] = rec
        return rec["record_id"]

    def add_pair(pid, ra, rb, scenario, trap, rationale, label, attrs=None):
        m = pair_meta(pid, ra, rb, scenario, trap, rationale, label, attrs)
        pairs_out.append(m["pair"])
        gold_out.append(m["gold"])

    # ---------- helpers to mint paired records ----------
    def mint_pair_records(scenario, label_code, i, mutate_b, *, value_a="1000000", value_b=None, trap="", rationale="", attrs=None, shared_url=False, force_url_a=None, force_url_b=None):
        """Create two records and one pair for quota cell."""
        if value_b is None:
            value_b = value_a
        a_type = "web"
        b_type = "web" if scenario == "S1" else "expert"
        ida, idb = rid(), rid()
        url_a = force_url_a if force_url_a is not None else web_url(seq["n"])
        if shared_url:
            url_b = url_a
        elif b_type == "expert":
            url_b = None
        else:
            url_b = force_url_b if force_url_b is not None else web_url(seq["n"] + 5000)

        oa, ob = {}, deepcopy(mutate_b) if mutate_b else {}
        # allow mutate_b to carry value overrides via special keys
        va = ob.pop("_value_a", value_a)
        vb = ob.pop("_value_b", value_b)
        extras_a = ob.pop("_extras_a", None)
        extras_b = ob.pop("_extras_b", None)
        scope_a = ob.pop("_scope_a", {})
        scope_b = {k: v for k, v in ob.items() if not k.startswith("_")}

        add_rec(make_record(ida, a_type, va, url=url_a, extras=extras_a, **scope_a))
        add_rec(make_record(idb, b_type, vb, url=url_b, extras=extras_b, **scope_b))
        pid = f"{scenario}-{label_code}-{i:02d}"
        add_pair(pid, ida, idb, scenario, trap, rationale, {
            "DUP": "DUPLICATE",
            "CON": "CONFLICT",
            "DIF": "DIFFERENT_SCOPE",
            "UNC": "UNCERTAIN",
        }[label_code], attrs)
        return ida, idb

    # ===================== S1 / S2 × 4 labels × 15 =====================
    for scenario in SCENARIOS:
        # --- DUPLICATE × 15 ---
        dup_specs = [
            ({}, "same_scope_same_value", "必要口径完全一致，规范化销量同为 100 万件。", []),
            ({}, "same_scope_same_value", "同口径同值；来源不同网页/专家。", ["independent_corroboration"] if scenario == "S2" else []),
            ({"_extras_b": {"source_excerpt": "转载前述机构口径：中国智能音箱2025零售销量100万件", "revision_info": None}}, "reprint_same_value", "同口径同值，摘录显示转载关系。", ["reprint"]),
            ({"_value_a": "1000000", "_value_b": "1000000.00"}, "decimal_string_equal", "规范化后精确等值（1000000 与 1000000.00）。", ["unit_pre_normalized"]),
            ({"_value_a": "1200000", "_value_b": "1200000"}, "same_scope_same_value", "同口径同值（120万件）。", []),
            ({"_extras_a": {"unit_raw": "万件", "value_raw": "100"}, "_extras_b": {"unit_raw": "件", "value_raw": "1000000"}, "_value_a": "1000000", "_value_b": "1000000"}, "unit_prenormalized", "原文单位不同，预处理已统一为件且数值一致。", ["unit_pre_normalized"]),
            ({"entity": "智能音箱（含屏）市场", "_scope_a": {"entity": "智能音箱（含屏）市场"}}, "alias_pre_aligned", "主体别名已在冻结字段对齐为同一 canonical。", []),
            ({}, "same_scope_same_value", "同口径同值基准例。", []),
            ({"period": "2024自然年", "_scope_a": {"period": "2024自然年"}, "_value_a": "980000", "_value_b": "980000"}, "same_scope_same_value", "2024 年同口径同值。", []),
            ({"market_scope.channel": "线上渠道", "_scope_a": {"market_scope.channel": "线上渠道"}, "_value_a": "600000", "_value_b": "600000"}, "same_scope_same_value", "线上渠道同口径同值。", []),
            ({"metric_definition": "销售额", "measurement_basis": "零售额", "unit_norm": "元", "_scope_a": {"metric_definition": "销售额", "measurement_basis": "零售额", "unit_norm": "元"}, "_value_a": "5000000000", "_value_b": "5000000000"}, "same_scope_same_value", "销售额指标同口径同值（元）。", []),
            ({}, "same_scope_same_value", "同口径同值。", []),
            ({"_extras_b": {"source_date": "2026-06-01", "revision_info": "同口径确认无修订，二次披露一致"}}, "same_scope_same_value", "后期披露与前期同口径同值。", []),
            ({"market_scope.product": "智能音箱整机", "_scope_a": {"market_scope.product": "智能音箱整机"}}, "same_scope_same_value", "产品范围均为整机，同值。", []),
            ({}, "same_scope_same_value", "同口径同值收尾例。", []),
        ]
        for i, (mut, trap, rat, attrs) in enumerate(dup_specs, 1):
            shared = scenario == "S1" and i == 3  # reprint may share path-like url? keep distinct urls except intentional
            mint_pair_records(scenario, "DUP", i, mut, trap=trap, rationale=rat, attrs=attrs, shared_url=False)

        # --- CONFLICT × 15 ---
        con_specs = [
            ({"_value_b": "1200000"}, "same_scope_diff_value", "口径一致，销量 100 万 vs 120 万件。", []),
            ({"_value_a": "1100000", "_value_b": "1300000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "1050000", "_extras_b": {"revision_info": "机构于2026-Q2将2025年零售销量由100万修订为105万"}}, "formal_revision_conflict", "同口径异值，附正式修订线索；主标签仍为 CONFLICT，不自动采信。", ["formal_revision"]),
            ({"_value_b": "900000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_a": "2000000", "_value_b": "1800000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"period": "2024自然年", "_scope_a": {"period": "2024自然年"}, "_value_a": "950000", "_value_b": "970000"}, "same_scope_diff_value", "2024 同口径异值。", []),
            ({"market_scope.channel": "线下渠道", "_scope_a": {"market_scope.channel": "线下渠道"}, "_value_a": "400000", "_value_b": "450000"}, "same_scope_diff_value", "线下渠道同口径异值。", []),
            ({"_value_b": "1000001"}, "same_scope_diff_value", "精确点值差 1，仍属 CONFLICT（无容差规则）。", []),
            ({"metric_definition": "销售额", "measurement_basis": "零售额", "unit_norm": "元", "_scope_a": {"metric_definition": "销售额", "measurement_basis": "零售额", "unit_norm": "元"}, "_value_a": "4800000000", "_value_b": "5100000000"}, "same_scope_diff_value", "销售额同口径异值。", []),
            ({"_value_b": "1150000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "1250000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "800000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "1400000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "990000"}, "same_scope_diff_value", "同口径异值。", []),
            ({"_value_b": "1210000"}, "same_scope_diff_value", "同口径异值。", []),
        ]
        for i, (mut, trap, rat, attrs) in enumerate(con_specs, 1):
            mint_pair_records(scenario, "CON", i, mut, value_a=mut.get("_value_a", "1000000"), value_b=mut.get("_value_b", "1200000"), trap=trap, rationale=rat, attrs=attrs)

        # --- DIFFERENT_SCOPE × 15 ---
        dif_specs = [
            ({"market_scope.region": "全球", "_value_b": "1000000"}, "diff_region_same_value", "地域中国 vs 全球；数值相同仍为不同口径。", []),
            ({"metric_definition": "出货量", "measurement_basis": "出货量", "_value_b": "1000000"}, "diff_metric", "零售销量 vs 出货量。", []),
            ({"value_nature": "预测期销量", "_value_b": "1000000"}, "hist_vs_forecast", "历史期 vs 预测期，不可直接合并。", []),
            ({"market_scope.channel": "线上渠道", "_value_b": "1000000"}, "diff_channel", "全部渠道 vs 线上渠道。", []),
            ({"market_scope.product": "智能音箱配件", "_value_b": "1000000"}, "diff_product", "整机市场默认产品 vs 配件。", []),
            ({"period": "2024自然年", "_value_b": "1000000"}, "diff_period", "2025 vs 2024。", []),
            ({"market_scope.coverage": "城镇零售市场", "_value_b": "1000000"}, "diff_coverage", "全部零售 vs 城镇零售。", []),
            ({"entity": "智能耳机市场", "_value_b": "1000000"}, "diff_entity", "不同主体市场。", []),
            # same URL different region — critical for URL baseline trap (S1 only meaningful; still valid for S2 with web url on A)
            ({"market_scope.region": "全球", "_value_b": "5000000"}, "same_url_diff_region", "同一 URL 页面含不同地域口径，不得因 URL 合并。", []),
            ({"metric_definition": "销售额", "measurement_basis": "零售额", "unit_norm": "元", "_value_b": "1000000"}, "diff_metric_unit", "销量（件）vs 销售额（元），口径与单位均不同。", []),
            ({"value_nature": "预测期销量", "_value_b": "1200000"}, "hist_vs_forecast", "历史与预测异值，主标签为口径差。", []),
            ({"market_scope.region": "华东", "_value_b": "300000"}, "diff_region", "中国 vs 华东。", []),
            ({"market_scope.channel": "线下渠道", "_value_b": "400000"}, "diff_channel", "全部 vs 线下。", []),
            ({"period": "2025H1", "_value_b": "500000"}, "diff_period", "自然年 vs 上半年。", []),
            ({"measurement_basis": "出厂口径销量", "metric_definition": "出厂销量", "_value_b": "1000000"}, "diff_measurement_basis", "零售口径 vs 出厂口径。", []),
        ]
        for i, (mut, trap, rat, attrs) in enumerate(dif_specs, 1):
            shared = trap == "same_url_diff_region" and scenario == "S1"
            # For S2 same_url case: only A has url; still mark trap for coverage note — use shared only S1
            mint_pair_records(
                scenario, "DIF", i, mut,
                value_a="1000000",
                value_b=mut.get("_value_b", "1000000"),
                trap=trap if not (trap == "same_url_diff_region" and scenario == "S2") else "diff_region_expert",
                rationale=rat if not (trap == "same_url_diff_region" and scenario == "S2") else "中国 vs 全球；专家侧无 URL，口径不同。",
                attrs=attrs,
                shared_url=shared,
            )

        # --- UNCERTAIN × 15 ---
        unc_specs = [
            ({"period": None, "_value_b": "1200000"}, "missing_period", "B 侧期间未知，其余未构成已确认口径差，标 UNCERTAIN。", []),
            ({"market_scope.region": None, "_value_b": "1000000"}, "missing_region", "地域未知。", []),
            ({"entity": None, "_value_b": "1000000"}, "missing_entity", "主体未知。", []),
            ({"metric_definition": None, "measurement_basis": None, "_value_b": "1000000"}, "missing_metric", "指标定义未知。", []),
            ({"_value_b": None}, "missing_value", "必要口径表面一致，但 B 无可比精确点值。", []),
            ({"unit_norm": None, "_value_b": "1000000"}, "missing_unit", "单位缺失，点值不可比。", []),
            ({"entity": "智能音箱市场（品牌零售口径待确认）", "_scope_a": {"entity": "智能音箱市场"}, "_value_b": "1000000"}, "unresolved_alias", "主体表述接近但未确认是否同一 canonical，不作 DUPLICATE。", []),
            # For unresolved alias: actually entities DIFFER as known strings → composite would say DIFFERENT_SCOPE.
            # Per annotation guide: unresolved alias should be UNCERTAIN by putting unknown on one side OR documenting as uncertain.
            # Fix: use unknown entity on B instead of different string.
            ({"entity": "unknown", "_value_b": "1000000"}, "unresolved_alias", "主体未确认（unknown），不能与已知主体匹配为同口径。", []),
            ({"period": "unknown", "_value_b": "1100000"}, "missing_period", "期间为 unknown。", []),
            ({"market_scope.channel": "待确认", "_value_b": "1000000"}, "missing_channel", "渠道待确认。", []),
            ({"value_nature": None, "_value_b": "1000000"}, "missing_value_nature", "数据性质未知（历史/预测未说明）。", []),
            ({"market_scope.coverage": None, "_value_b": "1000000"}, "missing_coverage", "覆盖对象未知。", []),
            ({"_value_a": None, "_value_b": "1000000"}, "missing_value", "A 侧无精确点值。", []),
            ({"period": None, "market_scope.region": None, "_value_b": "1000000"}, "multi_missing", "多项必要口径缺失。", []),
            ({"unit_norm": "套", "_value_b": "1000000"}, "incomparable_unit_without_conversion", "单位件 vs 套且无换算依据；不可比 → UNCERTAIN（非自动换算）。", []),
        ]
        # Fix index 7 duplicate unresolved — rebuild clean list
        unc_specs = [
            ({"period": None, "_value_b": "1200000"}, "missing_period", "B 侧期间未知，其余未构成已确认口径差。", []),
            ({"market_scope.region": None, "_value_b": "1000000"}, "missing_region", "地域未知。", []),
            ({"entity": None, "_value_b": "1000000"}, "missing_entity", "主体未知。", []),
            ({"metric_definition": None, "measurement_basis": None, "_value_b": "1000000"}, "missing_metric", "指标定义未知。", []),
            ({"_value_b": None}, "missing_value", "B 无可比精确点值。", []),
            ({"unit_norm": None, "_value_b": "1000000"}, "missing_unit", "单位缺失，点值不可比。", []),
            ({"entity": "unknown", "_value_b": "1000000"}, "unresolved_alias", "主体 unknown，不能与已知主体匹配为同口径。", []),
            ({"period": "unknown", "_value_b": "1100000"}, "missing_period", "期间为 unknown。", []),
            ({"market_scope.channel": "待确认", "_value_b": "1000000"}, "missing_channel", "渠道待确认。", []),
            ({"value_nature": None, "_value_b": "1000000"}, "missing_value_nature", "历史/预测性质未说明。", []),
            ({"market_scope.coverage": None, "_value_b": "1000000"}, "missing_coverage", "覆盖对象未知。", []),
            ({"_value_a": None, "_value_b": "1000000"}, "missing_value", "A 侧无精确点值。", []),
            ({"period": None, "market_scope.region": None, "_value_b": "1000000"}, "multi_missing", "多项必要口径缺失。", []),
            ({"unit_norm": "套", "_value_b": "1000000"}, "incomparable_unit_without_conversion", "单位件 vs 套且无换算；不可比。", []),
            ({"market_scope.product": "未知", "_value_b": "1000000"}, "missing_product", "产品范围未知。", []),
        ]
        for i, (mut, trap, rat, attrs) in enumerate(unc_specs, 1):
            mint_pair_records(
                scenario, "UNC", i, mut,
                value_a=mut.get("_value_a", "1000000"),
                value_b=mut.get("_value_b", "1000000"),
                trap=trap, rationale=rat, attrs=attrs,
            )

    # ===================== 12 multi-record cases =====================
    def add_case(cid, rids, note):
        cases.append({"case_id": cid, "record_ids": rids, "case_note": note})

    # Case 1: 3-way same scope conflict cluster
    c_ids = []
    for v, u in [("1000000", web_url(9001)), ("1200000", web_url(9002)), ("1100000", web_url(9003))]:
        i = rid("C")
        add_rec(make_record(i, "web", v, url=u, extras={"source_excerpt": "多源冲突案例"}))
        c_ids.append(i)
    add_case("CASE-01", c_ids, "同口径三来源异值冲突簇")

    # Case 2: same URL page carrying CN / Global / East-China rows
    u = web_url(9010)
    ids = []
    i = rid("C")
    add_rec(make_record(i, "web", "1000000", url=u, extras={"source_excerpt": "同页中国口径"}))
    ids.append(i)
    i = rid("C")
    add_rec(make_record(i, "web", "5000000", url=u, extras={"source_excerpt": "同页全球口径"}, **{"market_scope.region": "全球"}))
    ids.append(i)
    i = rid("C")
    add_rec(make_record(i, "web", "350000", url=u, extras={"source_excerpt": "同页华东口径"}, **{"market_scope.region": "华东"}))
    ids.append(i)
    add_case("CASE-02", ids, "同 URL 不同地域口径（3 条）")

    # Case 3: reprint chain same value
    u0 = web_url(9020)
    ids = []
    for n in range(3):
        i = rid("C")
        add_rec(make_record(i, "web", "1000000", url=web_url(9020 + n), extras={"source_excerpt": f"转载链节点{n+1}", "revision_info": "疑似转载同一原始出处"}))
        ids.append(i)
    add_case("CASE-03", ids, "转载链同口径同值 3 条")

    # Case 4: web + expert conflict + third web duplicate of expert
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9030))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1200000", url=None, extras={"source_excerpt": "专家访谈口径"})); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1200000", url=web_url(9031), extras={"source_excerpt": "与专家同值的网页"})); ids.append(i)
    add_case("CASE-04", ids, "网页100万 vs 专家120万，另有网页与专家同值")

    # Case 5: hist vs forecast same entity
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9040))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1300000", url=web_url(9041), value_nature="预测期销量")); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1000000", url=None)); ids.append(i)
    add_case("CASE-05", ids, "历史与预测并存；专家与历史同值")

    # Case 6: missing period cluster
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9050))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9051), period=None)); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1000000", url=None, period=None)); ids.append(i)
    add_case("CASE-06", ids, "部分记录期间缺失")

    # Case 7: sales vs shipment
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9060))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9061), metric_definition="出货量", measurement_basis="出货量")); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "950000", url=None, metric_definition="出货量", measurement_basis="出货量")); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9062))); ids.append(i)
    add_case("CASE-07", ids, "零售与出货混杂的四记录案例")

    # Case 8: formal revision timeline
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9070), extras={"source_date": "2026-01-15"})); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1080000", url=web_url(9070), extras={"source_date": "2026-07-01", "revision_info": "同页更新：2025零售销量修订为108万"})); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1080000", url=None, extras={"revision_info": "访谈确认看到修订稿"})); ids.append(i)
    add_case("CASE-08", ids, "正式修订线索：旧值/新值/专家确认新值，主标签层仍保留冲突语义")

    # Case 9: region hierarchy China / East China / Global
    ids = []
    for region, val, u in [("中国", "1000000", 9080), ("华东", "350000", 9081), ("全球", "5000000", 9082)]:
        i = rid("C")
        add_rec(make_record(i, "web", val, url=web_url(u), **{"market_scope.region": region}))
        ids.append(i)
    add_case("CASE-09", ids, "地域层级不同，不得纵向误合并")

    # Case 10: channel split online/offline/all
    ids = []
    for ch, val, u in [("全部渠道", "1000000", 9090), ("线上渠道", "600000", 9091), ("线下渠道", "400000", 9092), ("线上渠道", "610000", 9093)]:
        i = rid("C")
        add_rec(make_record(i, "web", val, url=web_url(u), **{"market_scope.channel": ch}))
        ids.append(i)
    add_case("CASE-10", ids, "渠道口径拆分与线上两源冲突")

    # Case 11: unit prenormalized vs raw confusion avoided
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9100), extras={"unit_raw": "万件", "value_raw": "100"})); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9101), extras={"unit_raw": "件", "value_raw": "1000000"})); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1000000", url=None, extras={"unit_raw": "百万件", "value_raw": "1"})); ids.append(i)
    add_case("CASE-11", ids, "原文单位不同，预处理已统一为件且同值")

    # Case 12: five-record mixed uncertain + conflict
    ids = []
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9110))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1200000", url=web_url(9111))); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "expert", "1200000", url=None)); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "1000000", url=web_url(9112), period=None)); ids.append(i)
    i = rid("C"); add_rec(make_record(i, "web", "5000000", url=web_url(9113), **{"market_scope.region": "全球"})); ids.append(i)
    add_case("CASE-12", ids, "五记录：同口径冲突 + 缺期间 + 全球口径")

    record_list = list(records.values())

    sample_input = {
        "sample_kind": "formal_synthetic_benchmark_v1",
        "sample_origin": "synthetic",
        "annotator": "B",
        "annotation_guide": "annotation-guide.md",
        "based_on_A_package": "A09-A交付包 v1.0 / CONTRACT v0.2",
        "required_scope_fields": DEFAULT_FIELDS,
        "records": record_list,
        "pairs": pairs_out,
        "cases": cases,
    }

    gold = {
        "sample_kind": "formal_synthetic_benchmark_v1",
        "sample_origin": "synthetic",
        "annotator": "B",
        "review_status": "initial_B_pending_A",
        "pairs": gold_out,
        "cases_gold_notes": [
            {
                "case_id": c["case_id"],
                "note": c.get("case_note"),
                "expected_behavior": "组级检查用；pair 级标签以 pairs 金标准为准，不将 case 自动展开为全连接金标准。",
            }
            for c in cases
        ],
    }

    # quota check
    from collections import Counter
    q = Counter((p["scenario"], g["gold_label"]) for p, g in zip(pairs_out, gold_out))
    assert len(pairs_out) == 120, len(pairs_out)
    assert len(cases) == 12, len(cases)
    for sc in SCENARIOS:
        for lab in LABELS:
            assert q[(sc, lab)] == 15, (sc, lab, q[(sc, lab)])

    # write JSON
    in_path = OUT / "sample-input.json"
    gold_path = OUT / "gold-labels.json"
    in_path.write_text(json.dumps(sample_input, ensure_ascii=False, indent=2), encoding="utf-8")
    gold_path.write_text(json.dumps(gold, ensure_ascii=False, indent=2), encoding="utf-8")

    sha = hashlib.sha256(in_path.read_bytes()).hexdigest()
    gsha = hashlib.sha256(gold_path.read_bytes()).hexdigest()

    # xlsx
    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="D9E2F3")
    header_font = Font(name="Arial", bold=True, size=11)
    body_font = Font(name="Arial", size=10)

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(wrap_text=True, vertical="center")

    # records sheet
    ws = wb.active
    ws.title = "records"
    rec_cols = [
        "record_id", "source_type", "source_id", "url", "entity", "metric_definition", "period",
        "region", "product", "channel", "coverage", "measurement_basis", "value_nature",
        "value_norm", "unit_norm", "value_raw", "unit_raw", "source_date", "revision_info", "source_excerpt",
    ]
    ws.append(rec_cols)
    for r in record_list:
        ws.append([
            r.get("record_id"), r.get("source_type"), r.get("source_id"), r.get("url"),
            r.get("entity"), r.get("metric_definition"), r.get("period"),
            (r.get("market_scope") or {}).get("region"),
            (r.get("market_scope") or {}).get("product"),
            (r.get("market_scope") or {}).get("channel"),
            (r.get("market_scope") or {}).get("coverage"),
            r.get("measurement_basis"), r.get("value_nature"),
            r.get("value_norm"), r.get("unit_norm"), r.get("value_raw"), r.get("unit_raw"),
            r.get("source_date"), r.get("revision_info"), r.get("source_excerpt"),
        ])
    style_header(ws)

    ws = wb.create_sheet("pairs")
    ws.append(["pair_id", "scenario", "record_a", "record_b", "trap_type", "sample_origin"])
    for p in pairs_out:
        ws.append([p["pair_id"], p["scenario"], p["record_a"], p["record_b"], p["trap_type"], p["sample_origin"]])
    style_header(ws)

    ws = wb.create_sheet("gold")
    ws.append(["pair_id", "scenario", "gold_label", "extra_attrs", "annotation_rationale", "annotator", "review_status"])
    for g in gold_out:
        ws.append([
            g["pair_id"], g["scenario"], g["gold_label"],
            ",".join(g.get("extra_attrs") or []),
            g["annotation_rationale"], g["annotator"], g["review_status"],
        ])
    style_header(ws)

    ws = wb.create_sheet("cases")
    ws.append(["case_id", "record_ids", "case_note"])
    for c in cases:
        ws.append([c["case_id"], ",".join(c["record_ids"]), c.get("case_note")])
    style_header(ws)

    ws = wb.create_sheet("quota")
    ws.append(["scenario", "gold_label", "count", "target"])
    for sc in SCENARIOS:
        for lab in LABELS:
            ws.append([sc, lab, q[(sc, lab)], 15])
    ws.append([])
    ws.append(["metric", "value"])
    ws.append(["pairs_total", len(pairs_out)])
    ws.append(["records_total", len(record_list)])
    ws.append(["cases_total", len(cases)])
    ws.append(["sample_input_sha256", sha])
    ws.append(["gold_labels_sha256", gsha])
    style_header(ws)

    for sheet in wb.worksheets:
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.font = body_font
        sheet.freeze_panes = "A2"
        for col in sheet.columns:
            letter = col[0].column_letter
            maxlen = 0
            for cell in col[:80]:
                maxlen = max(maxlen, len(str(cell.value)) if cell.value is not None else 0)
            sheet.column_dimensions[letter].width = min(48, max(12, maxlen + 2))

    xlsx_path = OUT / "sample-set.xlsx"
    wb.save(xlsx_path)

    meta = {
        "sample_input_sha256": sha,
        "gold_labels_sha256": gsha,
        "pairs": len(pairs_out),
        "records": len(record_list),
        "cases": len(cases),
        "quota": {f"{sc}|{lab}": q[(sc, lab)] for sc in SCENARIOS for lab in LABELS},
    }
    (OUT / "sample-manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()
