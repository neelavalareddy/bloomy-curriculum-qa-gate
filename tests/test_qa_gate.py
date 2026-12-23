import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bloomy_qa import checks as C  # noqa: E402
from bloomy_qa.gate import run_gate, score_against_truth  # noqa: E402
from bloomy_qa.mastery import evaluate_threshold, gate_decision, recommend, sweep  # noqa: E402
from bloomy_qa.report import build_report  # noqa: E402
from bloomy_qa.synthetic import DEFECT_RATES, SKILL_GRAPH, generate_items  # noqa: E402

CTX = {"graph": SKILL_GRAPH, "units": C.skill_units(SKILL_GRAPH)}


def clean_item(**kw):
    item = {"item_id": "SYN-T-1", "synthetic": True, "generator_id": "gen-test", "skill_id": "S03",
            "grade": 5, "unit_index": CTX["units"]["S03"],
            "prompt": 'Read the excerpt. "A small fox hid the spare key at dawn." Which choice best states the main idea?',
            "choices": ["It describes the setting", "It warns about a danger",
                        "It lists steps in order", "It sets up a contrast"],
            "answer": "It describes the setting", "explanation": "SYNTHETIC explanation."}
    item.update(kw)
    return item


def all_findings(item):
    return [f["check"] for f in (chk(item, CTX) for chk in C.ITEM_CHECKS) if f]


class TestChecks(unittest.TestCase):
    def test_clean_item_has_no_findings(self):
        self.assertEqual(all_findings(clean_item()), [])

    def test_answer_key_not_in_choices(self):
        self.assertIn("answer_key_not_in_choices", all_findings(clean_item(answer="All of the above")))
        self.assertIsNone(C.check_answer_key(clean_item(answer="  it DESCRIBES the setting. "), CTX))

    def test_duplicate_choices(self):
        ch = ["It describes the setting", "it describes  the setting", "It lists steps in order", "It sets up a contrast"]
        self.assertIsNotNone(C.check_duplicate_choices(clean_item(choices=ch), CTX))

    def test_unknown_skill(self):
        self.assertIsNotNone(C.check_unknown_skill(clean_item(skill_id="S13"), CTX))
        self.assertIsNone(C.check_prereq_order(clean_item(skill_id="S13"), CTX))

    def test_prereq_order(self):
        u = CTX["units"]
        self.assertIsNotNone(C.check_prereq_order(clean_item(skill_id="S05", unit_index=u["S03"]), CTX))
        self.assertIsNone(C.check_prereq_order(clean_item(skill_id="S05", unit_index=u["S05"]), CTX))

    def test_reading_level(self):
        dense = ('Read the excerpt. "The old baker fixed the fence, ' +
                 " ".join(["notwithstanding", "methodological", "epistemological", "juxtaposition"] * 7) +
                 '." Which choice best states the main idea?')
        self.assertIsNotNone(C.check_reading_level(clean_item(prompt=dense, grade=12), CTX))
        self.assertIsNone(C.check_reading_level(clean_item(grade=4), CTX))

    def test_distractor_length(self):
        long_ans = "It describes the setting, and it is clearly supported by details throughout the whole passage"
        ch = [long_ans, "It warns about a danger", "It lists steps in order", "It sets up a contrast"]
        self.assertIsNotNone(C.check_distractor_length(clean_item(choices=ch, answer=long_ans), CTX))

    def test_missing_explanation(self):
        for e in ("", "   ", None):
            self.assertIsNotNone(C.check_missing_explanation(clean_item(explanation=e), CTX))

    def test_duplicate_prompts(self):
        a = clean_item(item_id="A")
        b = clean_item(item_id="B")
        c = clean_item(item_id="C", prompt=a["prompt"].replace("Read the excerpt.", "Read the excerpt below."))
        d = clean_item(item_id="D", prompt='Read the excerpt. "Our neighbor traded a torn flag on the bus." Which choice best names how the text is organized?')
        dups = C.find_duplicate_prompts([a, b, c, d])
        self.assertEqual(sorted(dups), ["B", "C"])

    def test_skill_units_topological_and_cycle(self):
        u = CTX["units"]
        for s, v in SKILL_GRAPH.items():
            for p in v["prereqs"]:
                self.assertLess(u[p], u[s])
        with self.assertRaises(ValueError):
            C.skill_units({"A": {"prereqs": ["B"]}, "B": {"prereqs": ["A"]}})


class TestGate(unittest.TestCase):
    def test_verdicts(self):
        items = [clean_item(item_id="ok"), clean_item(item_id="warn", explanation="",
                            prompt='Read the excerpt. "My uncle sold a silver coin near the bridge." Which choice best explains the figure of speech?'),
                 clean_item(item_id="blk", answer="None of these",
                            prompt='Read the excerpt. "The night guard mailed a red kite late at night." Which choice best states a theme of the text?')]
        res = {r["item_id"]: r for r in run_gate(items, SKILL_GRAPH)}
        self.assertEqual(res["ok"]["verdict"], "pass")
        self.assertEqual(res["ok"]["findings"], [])
        self.assertEqual(res["warn"]["verdict"], "pass")
        self.assertEqual([f["check"] for f in res["warn"]["findings"]], ["missing_explanation"])
        self.assertEqual(res["blk"]["verdict"], "block")

    def test_synthetic_dataset_quota_and_labels(self):
        items, truth = generate_items(42, 240)
        self.assertEqual(len(items), 240)
        self.assertTrue(all(it["synthetic"] and it["item_id"].startswith("SYN-") for it in items))
        counts = {}
        for t in truth.values():
            if t["defect"]:
                counts[t["defect"]] = counts.get(t["defect"], 0) + 1
        for c, rate in DEFECT_RATES.items():
            self.assertEqual(counts.get(c, 0), int(round(rate * 240)), c)

    def test_scoring_counts_consistent(self):
        items, truth = generate_items(7, 240)
        s = score_against_truth(run_gate(items, SKILL_GRAPH), truth)
        for c, v in s["per_class"].items():
            self.assertEqual(v["tp"] + v["fn"], s["planted_counts"][c])


class TestMastery(unittest.TestCase):
    def setUp(self):
        self.students = [
            {"true_mastery": True, "attempts": [1] * 10},
            {"true_mastery": False, "attempts": [1] * 8 + [0] * 2},
            {"true_mastery": True, "attempts": [1] * 9 + [0]},
            {"true_mastery": False, "attempts": [0] * 10},
        ]

    def test_gate_decision_window(self):
        self.assertEqual(gate_decision([0] * 5 + [1] * 10, 95), (True, 15))
        self.assertEqual(gate_decision([1] * 5, 70), (False, None))
        self.assertEqual(gate_decision([1] * 9 + [0], 95), (False, None))
        self.assertEqual(gate_decision([1] * 9 + [0], 90), (True, 10))

    def test_sweep_math(self):
        rows = {r["threshold_pct"]: r for r in sweep(self.students)}
        self.assertEqual((rows[70]["false_pass_rate"], rows[70]["false_hold_rate"]), (0.5, 0.0))
        self.assertEqual((rows[80]["false_pass_rate"], rows[80]["false_hold_rate"]), (0.5, 0.0))
        self.assertEqual((rows[90]["false_pass_rate"], rows[90]["false_hold_rate"]), (0.0, 0.0))
        self.assertEqual((rows[95]["false_pass_rate"], rows[95]["false_hold_rate"]), (0.0, 0.5))
        self.assertEqual(rows[95]["min_correct_in_window"], 10)
        self.assertEqual(recommend(list(rows.values()))["recommended_threshold_pct"], 90)

    def test_recommend_not_forced_to_90(self):
        rows = [evaluate_threshold(self.students, 90)]
        rows[0] = dict(rows[0], false_pass_rate=0.3, false_hold_rate=0.0)
        rows.append(dict(rows[0], threshold_pct=95, false_pass_rate=0.0, false_hold_rate=0.1))
        self.assertEqual(recommend(rows)["recommended_threshold_pct"], 95)


class TestDeterminism(unittest.TestCase):
    def test_same_seed_same_hash(self):
        a = build_report(seed=11, n_students=150)
        b = build_report(seed=11, n_students=150)
        self.assertEqual(a["report_hash"], b["report_hash"])
        self.assertEqual(a["headline"], b["headline"])
        self.assertNotEqual(a["report_hash"], build_report(seed=12, n_students=150)["report_hash"])


if __name__ == "__main__":
    unittest.main()
