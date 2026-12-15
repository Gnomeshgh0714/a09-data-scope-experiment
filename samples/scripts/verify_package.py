#!/usr/bin/env python3
"""A09-B 交付包自检：哈希、配额、案例规模、引用与金标准对齐。

用法（在 A09-B交付包 目录下）：
    python scripts/verify_package.py

只读检查，不修改任何文件；失败时以非零退出码结束。
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("DUPLICATE", "CONFLICT", "DIFFERENT_SCOPE", "UNCERTAIN")
SCENARIOS = ("S1", "S2")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name: str) -> dict:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def main() -> None:
    required = ["sample-input.json", "gold-labels.json", "sample-set.xlsx", "sample-manifest.json"]
    for name in required:
        if not (ROOT / name).is_file():
            fail(f"缺少文件: {name}")

    sample, gold, manifest = load("sample-input.json"), load("gold-labels.json"), load("sample-manifest.json")

    actual_input = sha256(ROOT / "sample-input.json")
    actual_gold = sha256(ROOT / "gold-labels.json")
    if actual_input != manifest["sample_input_sha256"]:
        fail("sample-input.json 哈希与 manifest 不一致")
    if actual_gold != manifest["gold_labels_sha256"]:
        fail("gold-labels.json 哈希与 manifest 不一致")

    records = sample["records"]
    pairs = sample["pairs"]
    cases = sample["cases"]
    if len(pairs) != 120:
        fail(f"pairs 应为 120，实际 {len(pairs)}")
    if len(cases) != 12:
        fail(f"cases 应为 12，实际 {len(cases)}")
    if len(records) != manifest["records"]:
        fail(f"records 与 manifest 不一致: {len(records)} != {manifest['records']}")

    ids = [r["record_id"] for r in records]
    if len(ids) != len(set(ids)):
        fail("record_id 存在重复")
    id_set = set(ids)

    pair_ids = [p["pair_id"] for p in pairs]
    gold_ids = [g["pair_id"] for g in gold["pairs"]]
    if pair_ids != gold_ids:
        fail("pairs 与 gold-labels 的 pair_id 顺序/集合不一致")
    if len(set(pair_ids)) != len(pair_ids):
        fail("pair_id 存在重复")

    for p in pairs:
        if p["record_a"] not in id_set or p["record_b"] not in id_set:
            fail(f"{p['pair_id']} 引用了不存在的记录")
        if p["record_a"] == p["record_b"]:
            fail(f"{p['pair_id']} 两侧记录相同")
        if p["scenario"] not in SCENARIOS:
            fail(f"{p['pair_id']} scenario 非法: {p['scenario']}")

    for c in cases:
        n = len(c["record_ids"])
        if not 3 <= n <= 5:
            fail(f"{c['case_id']} 记录条数应在 3-5，实际 {n}")
        if len(set(c["record_ids"])) != n:
            fail(f"{c['case_id']} 记录重复")
        if any(r not in id_set for r in c["record_ids"]):
            fail(f"{c['case_id']} 引用了不存在的记录")

    gold_map = {g["pair_id"]: g for g in gold["pairs"]}
    for p in pairs:
        g = gold_map[p["pair_id"]]
        if g["gold_label"] not in LABELS:
            fail(f"{p['pair_id']} 金标准标签非法")
        if g["scenario"] != p["scenario"]:
            fail(f"{p['pair_id']} 金标准 scenario 与输入不一致")

    quota = Counter((p["scenario"], gold_map[p["pair_id"]]["gold_label"]) for p in pairs)
    for sc in SCENARIOS:
        for lab in LABELS:
            if quota[(sc, lab)] != 15:
                fail(f"配额 {sc}|{lab} 应为 15，实际 {quota[(sc, lab)]}")

    print("[OK] 包结构、哈希、引用与配额校验通过")
    print(f"  records={len(records)} pairs={len(pairs)} cases={len(cases)}")
    print(f"  sample-input.json  sha256={actual_input}")
    print(f"  gold-labels.json   sha256={actual_gold}")
    for sc in SCENARIOS:
        row = " ".join(f"{lab}={quota[(sc, lab)]}" for lab in LABELS)
        print(f"  {sc}: {row}")


if __name__ == "__main__":
    main()
