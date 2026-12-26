"""Aggregate replay and exact request-reach checks for the paper companion."""
from itertools import combinations
from pathlib import Path
import json
import math
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
API = runpy.run_path(str(ROOT / "analysis/comparisons/verify_results.py"))


class ComparisonTests(unittest.TestCase):
    def test_reach_agrees_with_enumeration(self):
        requests = [[1, 2, 2], [1, 3], [4], [5, 6], [1, 2, 3, 4]]
        pairs = [(i, g) for i, groups in enumerate(requests) for g in groups]
        eligible = {1, 2, 3, 4}
        for k in range(5):
            counts = []
            for chosen in combinations(eligible, k):
                check = API["reach_by_request"](pairs, eligible, set(chosen))
                observed = sum(bool(set(chosen).intersection(row)) for row in requests)
                self.assertEqual(check["high_reach"], observed)
                self.assertEqual(check["requests_by_eligible_count"], {"0": 1, "1": 1, "2": 2, "4": 1})
                counts.append(observed)
            self.assertAlmostEqual(check["random_expected_reach"], sum(counts) / math.comb(4, k))

    def test_unsupported_groups(self):
        check = API["reach_by_request"]([(0, 9), (0, 9)], set(), set())
        self.assertEqual(check["high_reach"], 0)
        self.assertEqual(check["random_expected_reach"], 0)
        with self.assertRaises(ValueError):
            API["reach_by_request"]([], {1, 2}, {4})
        with self.assertRaises(ValueError):
            API["reach_by_request"]([(2, 1), (1, 2)], {1, 2}, {1})

    def test_table_and_text_values(self):
        output = subprocess.check_output([sys.executable, "-B", "-m", "sidduet.cli", "verify-comparisons"],
                                         cwd=ROOT, text=True)
        result = json.loads(output)
        self.assertEqual(result, API["report"]())
        steps = result["catalog"]["four_hour"]["stages"]
        self.assertLess(steps["C"]["gap"],0)
        self.assertGreater(steps["D"]["gap"],0)
        self.assertEqual(sum(steps["B"][k]["n"] for k in ("search","rec")),1058)
        rank = result["ranking"]
        self.assertEqual(sum(v["all"]["events"] for v in rank["combined"].values()),755179)
        self.assertEqual(sum(v["changed"]["events"] for v in rank["combined"].values()),371)
        self.assertAlmostEqual(rank["macro"]["ndcg"]["delta"],.00003724598)
        self.assertEqual(rank["total_changes"], dict(hit_up=35, hit_down=35,
                         ndcg_only=301, credit_gained=35., credit_lost=35.))
        self.assertEqual([rank["target_changes"][role]["hit_up"] for role in
                          ("search", "rec")], [3, 32])
        self.assertEqual([round(day["reduction_percent"], 2)
                          for day in result["days"].values()], [2.92, 2.67])
        grid = result["grid"]
        self.assertEqual((grid["groups"], grid["items"]), (3462, 96332))
        self.assertEqual((grid["small_groups"], grid["small_items"]), (1473, 4524))
        self.assertEqual([round(100 * grid[k], 2) for k in ("small_observed", "small_exact")], [29.46, 34.40])
        for mode, obs, exp, p in (("equal_group", 60.60, 62.44, .001),
                                  ("item_weighted", 92.19, 91.28, .112),
                                  ("observation_weighted", 95.56, 95.69, .666)):
            r = grid["modes"][mode]
            self.assertEqual([round(100*r[k], 2) for k in ("observed", "exact")], [obs, exp])
            self.assertEqual(r["two_sided_p"], p)
            self.assertLess(r["jsd"], r["exact_jsd"])
        for name, total, chosen, rand, gain in (("first", 1595, 751, 649.77, .032),
                                               ("additional", 4719, 2888, 2372.00, -.791)):
            x = result["gensar"][name]
            self.assertEqual((x["requests"], x["high"]), (total, chosen))
            self.assertEqual(round(x["random"], 2), rand)
            self.assertEqual(round(x["gain_millinat"], 3), gain)
            self.assertAlmostEqual(x["selected_vs_pool_millinat"] - x["random_vs_pool_millinat"],
                                   x["gain_millinat"])
            if name == "additional":
                self.assertEqual(round(x["selected_vs_pool_millinat"], 3), 2.709)
                self.assertEqual(round(x["random_vs_pool_millinat"], 3), 3.501)
            self.assertLess(x["ci_millinat"][0], 0)
            self.assertGreater(x["ci_millinat"][1], 0)

    def test_paired_contrasts(self):
        report = API["report"]()
        first, second = (report["eligibility"][k] for k in ("first", "additional"))
        self.assertEqual([sum(x.values()) for x in second["requests"]], [4719, 1058])
        self.assertAlmostEqual(second["change"], .02730071355)
        self.assertGreater(second["bootstrap"]["family95"][0], 0)
        self.assertLess(first["bootstrap"]["family95"][0], 0)
        self.assertGreater(first["bootstrap"]["family95"][1], 0)
        self.assertEqual([x["scored"] for x in report["days"].values()], [44736, 34708])

    def test_version_and_table_identity(self):
        release = json.loads((ROOT / "RELEASE_STATUS.json").read_text())
        version = API["VERSION"]
        self.assertEqual(release["version"], version)
        self.assertEqual(release["cli_version"], version)
        for f in ("CITATION.cff", "pyproject.toml", "sidduet/__init__.py"):
            self.assertIn(version, (ROOT / f).read_text())
        self.assertEqual(release["table_numbers"]["forecast"], 3)
        self.assertEqual(release["table_numbers"]["click_ranking"], 4)
        # Pages and the offline server share one template.
        text = (ROOT / "index.html").read_text()
        for table in ("Table 3", "Table 4"):
            self.assertIn(table, text)
        for target in ("compare-weight", "compare-reach", "compare-cohort", "compare-days",
                       "compare-steps", "compare-ranking"):
            self.assertEqual(text.count('id="' + target + '"'), 1)
        self.assertIn('href="../"', (ROOT / "demo/index.html").read_text())
