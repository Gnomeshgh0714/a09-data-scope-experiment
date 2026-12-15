import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare import compare, numeric, DEFAULT_FIELDS
from evaluate import evaluate

class TestExperiment(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic-input.json").read_text(encoding="utf-8"))
        self.gold = json.loads((ROOT / "examples/synthetic-gold.json").read_text(encoding="utf-8"))
        self.pred = compare(self.data)
        self.modes = {m["mode"]: m for m in self.pred["results"]}
    def test_composite_labels(self):
        actual = {p["pair_id"]: p["predicted_label"] for p in self.modes["composite"]["pairs"]}
        expected = {p["pair_id"]: p["gold_label"] for p in self.gold["pairs"]}
        self.assertEqual(actual, expected)
    def test_baselines_differ_and_missing_url(self):
        url = {p["pair_id"]: p for p in self.modes["url"]["pairs"]}
        value = {p["pair_id"]: p for p in self.modes["value"]["pairs"]}
        self.assertEqual(url["p1"]["predicted_label"], "DIFFERENT_SCOPE")
        self.assertTrue(url["p3"]["same_group"])
        self.assertEqual(url["p4"]["predicted_label"], "UNCERTAIN")
        self.assertEqual(value["p1"]["predicted_label"], "DIFFERENT_SCOPE")
        self.assertTrue(value["p3"]["same_group"])
    def test_conflicts_never_select_and_unknown_not_bridge(self):
        c = self.modes["composite"]
        self.assertTrue({"r7", "r10", "r12"}.issubset(c["ungrouped_record_ids"]))
        group = next(g for g in c["groups"] if "r1" in g["record_ids"])
        self.assertEqual(group["status"], "unresolved_conflict")
        self.assertIsNone(group["selected_value"])
        self.assertEqual({x["value"] for x in group["candidate_values"]}, {"1000000","1200000"})
        self.assertNotIn("r4", group["record_ids"])
        self.assertNotIn("r7", group["record_ids"])
    def test_deterministic_membership(self):
        d = copy.deepcopy(self.data)
        d["records"].reverse()
        result = compare(d, "composite")["results"][0]
        before = self.modes["composite"]
        self.assertEqual(before["groups"], result["groups"])
        self.assertEqual(before["pairs"], result["pairs"])
    def test_invalid_inputs(self):
        d = copy.deepcopy(self.data)
        d["records"].append(d["records"][0])
        with self.assertRaises(ValueError): compare(d)
        d = copy.deepcopy(self.data)
        d["required_scope_fields"] = list(DEFAULT_FIELDS) + ["gold_label"]
        with self.assertRaises(ValueError): compare(d)
    def test_numeric_exact_and_zero(self):
        self.assertEqual(numeric({"value_norm":"1000000.00","unit_norm":"件"}), ("件","1000000"))
        self.assertEqual(numeric({"value_norm":"-0.00","unit_norm":"件"}), ("件","0"))
        self.assertEqual(numeric({"value_norm":"1.234567890123456789012345678901","unit_norm":"件"})[1],
                         "1.234567890123456789012345678901")
        self.assertIsNone(numeric({"value_norm":"NaN","unit_norm":"件"}))
        self.assertIsNone(numeric({"value_norm":True,"unit_norm":"件"}))
    def test_evaluation(self):
        out = evaluate(self.pred, self.gold)
        c = next(m for m in out["results"] if m["mode"] == "composite")
        self.assertEqual(c["macro_f1"], 1.0)  # calibration fixture only
        self.assertEqual(c["false_merge_count"], 0)
        self.assertEqual(c["missed_group_count"], 0)
        with self.assertRaises(ValueError): evaluate(self.pred, {"pairs": self.gold["pairs"][:-1]})
    def test_scenario_breakdown_and_errors(self):
        out = evaluate(self.pred, self.gold)
        for m in out["results"]:
            self.assertEqual(set(m["by_scenario"]), {"S1", "S2"})
            self.assertEqual(sum(x["pair_count"] for x in m["by_scenario"].values()), m["pair_count"])
            self.assertEqual(sum(x["false_merge_count"] for x in m["by_scenario"].values()), m["false_merge_count"])
        url = next(m for m in out["results"] if m["mode"] == "url")
        self.assertTrue(any(x["pair_id"] == "p3" and x["false_merge"] for x in url["error_cases"]))
    def test_fixed_macro_support(self):
        small = {"pairs": [{"pair_id":"x","gold_label":"DUPLICATE"}]}
        pred = {"results":[{"mode":"url","pairs":[{"pair_id":"x","predicted_label":"CONFLICT","same_group":False,"review_required":True}]}]}
        m = evaluate(pred, small)["results"][0]
        self.assertEqual(m["macro_f1_defined_classes"], 1)
        self.assertEqual(m["macro_f1"], 0.0)
        self.assertIsNone(m["conflict_recall"])
    def test_reject_mismatched_scenario(self):
        pred = copy.deepcopy(self.pred)
        pred["results"][1]["pairs"][0]["scenario"] = "S2"
        with self.assertRaises(ValueError): evaluate(pred, self.gold)
    def test_extreme_decimal_scale(self):
        self.assertIsNone(numeric({"value_norm":"0E-1000000","unit_norm":"件"}))
    def test_missing_both_does_not_match(self):
        d = copy.deepcopy(self.data)
        d["records"][0]["period"] = None
        d["records"][1]["period"] = None
        r = compare(d,"composite")["results"][0]["pairs"][0]
        self.assertEqual(r["predicted_label"], "UNCERTAIN")
        self.assertFalse(r["same_group"])

if __name__ == "__main__":
    unittest.main()
