#!/usr/bin/env python3
"""A09 independent pair-level evaluation with scenario breakdown and errors."""
import argparse
import hashlib
import json
from pathlib import Path

LABELS = ("DUPLICATE", "CONFLICT", "DIFFERENT_SCOPE", "UNCERTAIN")

def ratio(a, b):
    return a / b if b else None

def metrics(pairs, gold):
    matrix = {a: {b: 0 for b in LABELS} for a in LABELS}
    false_merge = missed = negative = positive = review = 0
    split = {a: {"count": 0, "denominator": 0} for a in ("DIFFERENT_SCOPE", "UNCERTAIN")}
    errors = []
    for row in pairs:
        a, b = gold[row["pair_id"]], row["predicted_label"]
        if b not in LABELS or type(row["same_group"]) is not bool or type(row["review_required"]) is not bool:
            raise ValueError("invalid predicted label or group/review flag")
        matrix[a][b] += 1
        merged = row["same_group"]
        fm = a in split and merged
        mg = a not in split and not merged
        if a in split:
            negative += 1
            false_merge += int(fm)
            split[a]["denominator"] += 1
            split[a]["count"] += int(fm)
        else:
            positive += 1
            missed += int(mg)
        review += int(row["review_required"])
        if a != b or fm or mg:
            errors.append({"pair_id": row["pair_id"], "scenario": row.get("scenario"),
                           "record_a": row.get("record_a"), "record_b": row.get("record_b"),
                           "gold_label": a, "predicted_label": b, "same_group": merged,
                           "false_merge": fm, "missed_group": mg, "reason": row.get("reason")})
    per_label = {}
    for a in LABELS:
        tp = matrix[a][a]
        actual = sum(matrix[a].values())
        predicted = sum(matrix[x][a] for x in LABELS)
        per_label[a] = {"precision": ratio(tp, predicted), "recall": ratio(tp, actual),
                        "f1": ratio(2 * tp, actual + predicted),
                        "support": actual, "predicted_count": predicted}
    # Fixed supported gold classes make Macro-F1 comparable across methods.
    supported = [m["f1"] for m in per_label.values() if m["support"] > 0]
    for v in split.values():
        v["rate"] = ratio(v["count"], v["denominator"])
    return {"pair_count": len(pairs), "confusion_matrix_gold_rows": matrix,
            "per_label": per_label, "macro_f1": ratio(sum(supported), len(supported)),
            "macro_f1_defined_classes": len(supported),
            "false_merge_rate": ratio(false_merge, negative),
            "false_merge_count": false_merge, "false_merge_denominator": negative,
            "false_merge_by_gold_label": split,
            "missed_group_rate": ratio(missed, positive),
            "missed_group_count": missed, "missed_group_denominator": positive,
            "conflict_precision": per_label["CONFLICT"]["precision"],
            "conflict_recall": per_label["CONFLICT"]["recall"],
            "uncertain_recall": per_label["UNCERTAIN"]["recall"],
            "review_rate": ratio(review, len(pairs)), "error_cases": errors}

def evaluate(predictions, gold):
    items = gold["pairs"]
    g = {x["pair_id"]: x["gold_label"] for x in items}
    if not g or len(g) != len(items) or any(v not in LABELS for v in g.values()):
        raise ValueError("gold labels must be valid, nonempty and unique")
    results = []
    seen_modes = set()
    reference = None
    for method in predictions["results"]:
        mode = method["mode"]
        if mode not in ("url", "value", "composite") or mode in seen_modes:
            raise ValueError("invalid or duplicate method mode")
        seen_modes.add(mode)
        pairs = method["pairs"]
        ids = {x["pair_id"] for x in pairs}
        if len(ids) != len(pairs) or ids != set(g):
            raise ValueError("predicted and gold pair IDs must match exactly")
        signature = {x["pair_id"]: (x.get("record_a"), x.get("record_b"), x.get("scenario")) for x in pairs}
        if reference is not None and signature != reference:
            raise ValueError("methods must use identical record pairs and scenarios")
        reference = signature
        partitions = {}
        for row in pairs:
            scenario = row.get("scenario") or "UNSPECIFIED"
            partitions.setdefault(scenario, []).append(row)
        result = {"mode": mode, **metrics(pairs, g)}
        result["by_scenario"] = {k: metrics(v, g) for k, v in sorted(partitions.items())}
        results.append(result)
    if not results:
        raise ValueError("at least one method result is required")
    return {"rule_version": predictions.get("rule_version"),
            "evaluation_version": "0.2.0", "input_sha256": predictions.get("input_sha256"),
            "results": results,
            "notes": "Macro-F1 averages gold-supported labels (same set for every method); group-level, real/synthetic, provenance and human cost review remain separate."}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--predictions", type=Path, required=True)
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    try:
        predictions = args.predictions.read_bytes()
        gold = args.gold.read_bytes()
        result = evaluate(json.loads(predictions), json.loads(gold))
        result["predictions_sha256"] = hashlib.sha256(predictions).hexdigest()
        result["gold_sha256"] = hashlib.sha256(gold).hexdigest()
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write(chr(10))
    except (ValueError, KeyError, OSError, TypeError) as exc:
        ap.error(str(exc))

if __name__ == "__main__":
    main()
