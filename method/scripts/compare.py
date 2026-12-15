#!/usr/bin/env python3
"""A09 controlled three-mode comparator; standard library only."""
import argparse
import hashlib
import json
import time
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

VERSION = "0.2.0"
MODES = {"url": "A0", "value": "A1", "composite": "A2"}
DEFAULT_FIELDS = ("entity", "metric_definition", "period", "market_scope.region",
                  "market_scope.product", "market_scope.channel",
                  "market_scope.coverage", "measurement_basis", "value_nature")
UNKNOWN = {"", "unknown", "未知", "待确认", "未说明", "null", "none", "n/a", "na"}
EVIDENCE = ("record_id", "source_type", "source_id", "url", "source_excerpt",
            "source_date", "source_locator", "revision_info", "version",
            "value_raw", "unit_raw", "value_norm", "unit_norm", "precision")

def known(v):
    return isinstance(v, str) and v.strip().casefold() not in UNKNOWN

def canonical(v):
    return v.strip() if known(v) else None

def field(record, path):
    for k in path.split("."):
        if not isinstance(record, dict):
            return None
        record = record.get(k)
    return canonical(record)

def numeric(record):
    raw = record.get("value_norm")
    unit = canonical(record.get("unit_norm"))
    if unit is None or isinstance(raw, bool) or not isinstance(raw, (str, int)):
        return None
    try:
        n = Decimal(raw)
        if not n.is_finite() or abs(n.adjusted()) > 1000 or len(n.as_tuple().digits) > 1000 or abs(n.as_tuple().exponent) > 2000:
            return None
    except (InvalidOperation, ValueError, OverflowError):
        return None
    # Avoid Decimal.normalize() context rounding, keep exact representation.
    v = format(n, "f")
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    if n == 0:
        v = "0"
    return (unit, v)

def scope(record, fields):
    return tuple(field(record, f) for f in fields)

def key_for(record, mode, fields):
    n = numeric(record)
    if mode == "url":
        u = canonical(record.get("url"))
        return ("url", u) if u else None
    if mode == "value":
        return ("value", *n) if n else None
    sc = scope(record, fields)
    if any(v is None for v in sc) or n is None:
        return None
    return ("scope", *sc, "unit", n[0])

def group_id(key, mode, fields):
    raw = json.dumps([VERSION, mode, list(fields) if mode == "composite" else [], key],
                     ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return mode + "-" + hashlib.sha256(raw).hexdigest()

def evidence(r):
    return {k: r[k] for k in EVIDENCE if k in r}

def label(a, b, mode, fields):
    av, bv = numeric(a), numeric(b)
    if mode == "composite":
        aa, bb = scope(a, fields), scope(b, fields)
        diff = [f for f, x, y in zip(fields, aa, bb) if x is not None and y is not None and x != y]
        missing = [f for f, x, y in zip(fields, aa, bb) if x is None or y is None]
        if diff:
            return "DIFFERENT_SCOPE", "known scope differences: " + ", ".join(diff)
        if missing:
            return "UNCERTAIN", "missing required scope: " + ", ".join(missing)
    elif mode == "url":
        au, bu = canonical(a.get("url")), canonical(b.get("url"))
        if not au or not bu:
            return "UNCERTAIN", "URL missing; baseline cannot compare"
        if au != bu:
            return "DIFFERENT_SCOPE", "different URL; baseline inference only"
    elif mode == "value":
        if av is None or bv is None or av[0] != bv[0]:
            return "UNCERTAIN", "missing or incomparable normalized point values"
        if av != bv:
            return "DIFFERENT_SCOPE", "different value; baseline inference only"
        return "DUPLICATE", "equal normalized value and unit; baseline inference only"
    if av is None or bv is None or av[0] != bv[0]:
        return "UNCERTAIN", "missing or incomparable normalized point values"
    if av == bv:
        return "DUPLICATE", "comparable normalized values equal"
    return "CONFLICT", "comparable normalized values differ; no automatic selection"

def validate(data):
    if not isinstance(data, dict):
        raise ValueError("input must be an object")
    records = data.get("records")
    pairs = data.get("pairs")
    cases = data.get("cases", [])
    if not isinstance(records, list) or not records or not isinstance(pairs, list) or not isinstance(cases, list):
        raise ValueError("records must be nonempty; pairs/cases must be arrays")
    by_id = {}
    for r in records:
        if not isinstance(r, dict) or not known(r.get("record_id")):
            raise ValueError("invalid record_id")
        rid = r["record_id"]
        if rid != rid.strip() or rid in by_id:
            raise ValueError("duplicate or untrimmed record_id: " + rid)
        by_id[rid] = r
    fields = data.get("required_scope_fields", list(DEFAULT_FIELDS))
    if (not isinstance(fields, list) or not all(known(x) for x in fields)
            or len(set(fields)) != len(fields) or not set(DEFAULT_FIELDS).issubset(fields)):
        raise ValueError("required_scope_fields must include unique default fields")
    # Prevent accidental experimental leakage: extra scope fields must not be identifiers, sources, values or labels.
    banned = ("value", "url", "source", "record_id", "pair_id", "gold", "label", "group", "revision", "version", "unit", "precision")
    for f in fields:
        if f not in DEFAULT_FIELDS and any(x in f.casefold() for x in banned):
            raise ValueError("extra scope field must express scope, not value/source/label: " + f)
    for arr, ident in ((pairs, "pair_id"), (cases, "case_id")):
        seen = set()
        for item in arr:
            if not isinstance(item, dict) or not known(item.get(ident)) or item[ident] in seen:
                raise ValueError("invalid or duplicate " + ident)
            seen.add(item[ident])
            ids = [item.get("record_a"), item.get("record_b")] if ident == "pair_id" else item.get("record_ids")
            if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in by_id for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("invalid record references: " + item[ident])
    return by_id, pairs, cases, fields

def run_mode(by_id, pairs, cases, fields, mode):
    start = time.perf_counter()
    buckets, membership = defaultdict(list), {}
    for rid, r in by_id.items():
        key = key_for(r, mode, fields)
        gid = group_id(key, mode, fields) if key is not None else None
        membership[rid] = gid
        if gid is not None:
            buckets[gid].append(r)
    groups = []
    for gid, rs in sorted(buckets.items()):
        vals = defaultdict(list)
        missing = []
        for r in rs:
            n = numeric(r)
            if n is None:
                missing.append(r["record_id"])
            else:
                vals[n].append(r["record_id"])
        if len({n[0] for n in vals}) > 1:
            status = "incomparable_values"
        elif len(vals) > 1:
            status = "unresolved_conflict"
        elif missing:
            status = "insufficient_value"
        else:
            status = "single_value"
        groups.append({"group_id": gid, "record_ids": sorted(r["record_id"] for r in rs),
                       "candidate_values": [{"unit": u, "value": v, "record_ids": sorted(ids)}
                                            for (u, v), ids in sorted(vals.items())],
                       "missing_value_record_ids": sorted(missing), "status": status,
                       "selected_value": None, "review_required": status != "single_value",
                       "evidence": [evidence(r) for r in sorted(rs, key=lambda r: r["record_id"])]})
    out_pairs = []
    for pair in pairs:
        aid, bid = pair["record_a"], pair["record_b"]
        a, b = by_id[aid], by_id[bid]
        la, why = label(a, b, mode, fields)
        ga, gb = membership[aid], membership[bid]
        out_pairs.append({"pair_id": pair["pair_id"], "record_a": aid, "record_b": bid,
                          "scenario": pair.get("scenario"), "predicted_label": la,
                          "same_group": ga is not None and ga == gb, "group_a": ga, "group_b": gb,
                          "reason": why, "review_required": la in ("CONFLICT", "UNCERTAIN"),
                          "evidence": [evidence(a), evidence(b)]})
    case_results = []
    for case in cases:
        case_members = defaultdict(list)
        unknown = []
        for rid in case["record_ids"]:
            gid = membership[rid]
            if gid is None:
                unknown.append(rid)
            else:
                case_members[gid].append(rid)
        case_results.append({"case_id": case["case_id"],
                             "groups": [{"group_id": g, "record_ids": sorted(ids)}
                                        for g, ids in sorted(case_members.items())],
                             "ungrouped_record_ids": sorted(unknown)})
    return {"mode": mode, "method_id": MODES[mode], "pairs": out_pairs,
            "groups": groups, "cases": case_results,
            "ungrouped_record_ids": sorted(k for k, v in membership.items() if v is None),
            "elapsed_ms": round((time.perf_counter() - start) * 1000, 3)}

def compare(data, mode="all", input_sha256=None):
    by_id, pairs, cases, fields = validate(data)
    if mode not in (*MODES, "all"):
        raise ValueError("unknown mode")
    return {"rule_version": VERSION, "input_sha256": input_sha256,
            "required_scope_fields": fields, "record_count": len(by_id),
            "results": [run_mode(by_id, pairs, cases, fields, m)
                        for m in (MODES if mode == "all" else [mode])]}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--mode", choices=[*MODES, "all"], default="all")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    try:
        raw = args.input.read_bytes()
        result = compare(json.loads(raw), args.mode, hashlib.sha256(raw).hexdigest())
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
    except (ValueError, OSError) as exc:
        ap.error(str(exc))

if __name__ == "__main__":
    main()
