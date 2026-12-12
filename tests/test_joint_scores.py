import json
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parents[1] / "analysis/comparisons"
API = runpy.run_path(str(HERE / "joint_scores.py"))


class JointScores(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((HERE / "synthetic.jsonl").read_text())

    def test_order_changes_across_codes(self):
        scores = API["score"](self.case, 1)
        self.assertEqual(scores["pool"], (0, 0))
        self.assertEqual(scores["task"], (1, 1))

    def test_empty_beam_and_miss(self):
        missing = dict(self.case, target="other")
        empty = dict(self.case, codes=[])
        data = API["evaluate"]([self.case, missing, empty], 1)["search"]
        self.assertEqual(data["requests"], 3)
        self.assertAlmostEqual(data["hit@1"]["delta"], 1/3)

    def test_tie_and_invalid_mass(self):
        self.assertEqual(API["metric"]({"a": 1, "b": 1}, "b", 1), (.5, .5))
        self.case["codes"][0]["members"][0]["pool"] = .2
        with self.assertRaises(ValueError):
            API["score"](self.case, 10)

    def test_changed_credit_including_ties(self):
        pairs = [((0., 0.), (.5, .5)), ((1., .8), (.75, .5)),
                 ((1., .75), (1., .5)), ((0., 0.), (0., 0.))]
        self.assertEqual(API["target_changes"](pairs),
                         dict(hit_up=1, hit_down=1, ndcg_only=1,
                              credit_gained=.5, credit_lost=.25))
        out = API["evaluate"]([self.case], 1)["search"]
        self.assertEqual(out["target_changes"]["hit_up"], 1)

    def test_duplicate_item(self):
        self.case["codes"][1]["members"][0]["id"] = "a"
        with self.assertRaises(ValueError):
            API["score"](self.case, 10)
