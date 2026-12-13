import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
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
        self.assertEqual(data["target_in_beam"], 1)
        self.assertEqual(data["empty_beams"], 1)
        self.assertAlmostEqual(data["hit@1"]["delta"], 1 / 3)

    def test_tie_and_invalid_mass(self):
        self.assertEqual(API["metric"]({"a": 1, "b": 1}, "b", 1), (0.5, 0.5))
        self.case["codes"][0]["members"][0]["pool"] = 0.2
        with self.assertRaises(ValueError):
            API["score"](self.case, 10)

    def test_changed_credit_including_ties(self):
        pairs = [
            ((0.0, 0.0), (0.5, 0.5)),
            ((1.0, 0.8), (0.75, 0.5)),
            ((1.0, 0.75), (1.0, 0.5)),
            ((0.0, 0.0), (0.0, 0.0)),
        ]
        self.assertEqual(
            API["target_changes"](pairs),
            dict(hit_up=1, hit_down=1, ndcg_only=1, credit_gained=0.5, credit_lost=0.25),
        )
        out = API["evaluate"]([self.case], 1)["search"]
        self.assertEqual(out["target_changes"]["hit_up"], 1)

    def test_duplicate_item(self):
        self.case["codes"][1]["members"][0]["id"] = "a"
        with self.assertRaises(ValueError):
            API["score"](self.case, 10)

    def test_paired_tasks_from_cli(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "sidduet.cli",
                "joint-scores",
                "analysis/comparisons/paired_beams.jsonl",
                "--k",
                "1",
            ],
            cwd=HERE.parents[1],
            capture_output=True,
            check=True,
            text=True,
        )
        rows = json.loads(result.stdout)
        self.assertEqual(rows["search"]["hit@1"]["delta"], 1)
        self.assertEqual(rows["rec"]["hit@1"]["delta"], -1)
        self.assertEqual(rows["search"]["target_changes"]["hit_up"], 1)
        self.assertEqual(rows["rec"]["target_changes"]["hit_down"], 1)

    def test_malformed_beam_identifies_the_row(self):
        for row in (
            dict(self.case, target=None),
            dict(self.case, codes=None),
            dict(self.case, codes=[{"id": 0}]),
            {},
            [],
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "Row 2:"):
                API["evaluate"]([self.case, row], 1)

    def test_numeric_zero_is_a_valid_id(self):
        self.case["codes"][0]["id"] = 0
        self.case["codes"][1]["members"][0]["id"] = 0
        self.case["target"] = 0
        self.assertEqual(API["score"](self.case, 1)["task"], (1, 1))
        self.case["target"] = "0"
        self.assertEqual(API["score"](self.case, 1)["task"], (0, 0))

    def test_invalid_scores_or_mass(self):
        for invalid in (float("nan"), float("inf"), False, 0.01, 0, -0.1):
            with self.subTest(logp=invalid), self.assertRaises(ValueError):
                self.case["codes"][0]["logp"] = invalid
                API["score"](self.case, 1)

    def test_invalid_json_does_not_echo_the_record(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "broken.jsonl"
            source.write_text(json.dumps(self.case) + "\n{private record\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", str(HERE / "joint_scores.py"), str(source)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Row 2: invalid JSON", result.stderr)
        self.assertNotIn("private record", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
