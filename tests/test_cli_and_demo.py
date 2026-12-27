"""Tests for the SIDDuet package CLI and the three-workflow browser demo."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CLIAndDemoTests(unittest.TestCase):
    def test_cli_version_and_verify_table2(self) -> None:
        ver = subprocess.run(
            [sys.executable, "-m", "sidduet.cli", "--version"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("0.6.2", ver.stdout)

        t2 = subprocess.run(
            [sys.executable, "-m", "sidduet.cli", "verify-table2"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        lines = [line for line in t2.stdout.strip().splitlines() if line]
        self.assertEqual(len(lines), 7)  # header + 6 rows (summary prints to stderr)
        self.assertTrue(lines[0].startswith("dataset,mapping,groups,observed_jsd"))
        self.assertTrue(
            any(line.startswith("kuaisar,grid,3462,0.132,0.158,0.154,60.60%") for line in lines[1:])
        )

    def test_browser_example_covers_three_workflows(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(ROOT / "demo/browser_example.py")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["status"], "pass")
        self.assertEqual(payload["version"], "0.6.2")

        preview = json.loads((ROOT / "demo/preview.json").read_text())
        fresh = {k: v for k, v in payload.items() if k not in ("steps", "python")}
        # Only the two synthetic shuffle means can vary with platform math libraries.
        for key in ("band_reference", "exact_reference"):
            saved_mean = preview["workflow1"][key].pop("mean_jsd")
            fresh_mean = fresh["workflow1"][key].pop("mean_jsd")
            self.assertAlmostEqual(saved_mean, fresh_mean, delta=1e-14)
        self.assertEqual(preview, fresh)
        search = payload["beams"]["search"]
        self.assertEqual(search["metrics"]["1"]["pool"][0], 0)
        self.assertEqual(search["metrics"]["2"]["pool"][0], 0.5)
        self.assertEqual(search["metrics"]["1"]["task"][0], 1)
        self.assertEqual(payload["beams"]["rec"]["metrics"]["1"]["task"][0], 0)
        self.assertIn("task", payload["table4"][0])
        self.assertIn("view", payload["table3"][0])
        self.assertEqual(payload["comparisons"]["version"], payload["version"])
        self.assertEqual(payload["comparisons"]["gensar"]["additional"]["high"], 2888)
        wf1 = payload["workflow1"]
        self.assertEqual(wf1["common_items"], 8)
        self.assertEqual(wf1["covered_common_items"], 8)
        self.assertEqual([g["rank"] for g in wf1["groups"]], [1, 2])
        self.assertEqual([g["percentile"] for g in wf1["groups"]], [100.0, 50.0])
        for g in wf1["groups"]:
            for role in ("search", "rec"):
                m = next(m for m in g["members"] if m[f"is_{role}_leader"])
                for task in ("search", "rec"):
                    self.assertIn(f"{m[task + '_count']} ({m[task + '_share']:.2%})",
                                  g[role + "_leader_traffic"])
        self.assertEqual(wf1["collision_groups"], 2)
        self.assertEqual(len(wf1["groups"]), 2)
        self.assertGreaterEqual(wf1["observed_mean_jsd"], 0.0)
        self.assertLessEqual(wf1["observed_mean_jsd"], 1.0)
        self.assertEqual(wf1["band_reference"]["draws"], 199)
        self.assertEqual(wf1["exact_reference"]["draws"], 199)
        self.assertEqual(len(payload["table2"]), 6)

        self.assertEqual(payload["coverage"]["join_coverage"], 1.0)
        metrics = {row["role"]: row for row in payload["metrics"]}
        self.assertEqual(set(metrics), {"search", "rec"})
        for row in metrics.values():
            self.assertEqual((row["covered_units"], row["units"]), (1, 2))
        self.assertEqual(metrics["search"]["ndcg10"], 0.815465)
        self.assertEqual(metrics["search"]["covered_ndcg10"], 0.630930)
        self.assertEqual(metrics["rec"]["ndcg10"], 0.750000)
        self.assertEqual(metrics["rec"]["covered_ndcg10"], 1.000000)
        self.assertEqual(len(payload["table4"]), 2)

        pooling = payload["pooling_synthetic"]
        self.assertEqual(pooling["pooled"]["alpha"], 10.0)
        self.assertEqual(pooling["task_conditioned"]["alpha"], 10.0)
        self.assertEqual(pooling["shrinkage"]["beta"], 10.0)
        for rule in ("pooled", "task_conditioned", "shrinkage"):
            self.assertGreater(pooling[rule]["macro_loss"], 0.0)
        self.assertAlmostEqual(
            pooling["delta_nats"],
            pooling["pooled"]["macro_loss"] - pooling["task_conditioned"]["macro_loss"],
        )
        self.assertEqual(len(payload["table3"]), 6)
        primary = [row for row in payload["table3"] if row.get("primary")]
        self.assertEqual(len(primary), 1)
        self.assertIn("primary", primary[0]["view"])
        self.assertNotIn("*", primary[0]["view"])
        self.assertLess(primary[0]["first_ci_mnats"][0], 0)
        self.assertGreater(primary[0]["first_ci_mnats"][1], 0)
        self.assertEqual(len(payload["cohort_sensitivity"]), 2)

    def test_worker_file_list_matches_repo(self) -> None:
        worker_js = (ROOT / "demo/python-worker.js").read_text(encoding="utf-8")
        block = re.search(r"const FILES = \[(.*?)\];", worker_js, flags=re.S)
        self.assertIsNotNone(block)
        paths = re.findall(r'"([^"]+)"', block.group(1))
        self.assertGreaterEqual(len(paths), 15)
        for rel in paths:
            self.assertTrue((ROOT / rel).is_file(), f"Missing worker file: {rel}")

    def test_gzipped_adapted_maps_and_replay_cli(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("sid_map_io", ROOT / "scripts/sid_map_io.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        prov = json.loads((ROOT / "data/adapted_maps/PROVENANCE.json").read_text(encoding="utf-8"))
        self.assertEqual(len(prov["files"]), 8)
        for entry in prov["files"]:
            path = ROOT / "data/adapted_maps" / entry["file"]
            self.assertTrue(path.is_file(), f"Missing adapted map: {path}")
            self.assertEqual(path.stat().st_size, entry["gzip_bytes"])
        # Verify gzipped map loads cleanly via sid_map_io
        qilin_grid = mod.load_sid_map(ROOT / "data/adapted_maps/qilin_grid.csv.gz")
        self.assertEqual(len(qilin_grid), 20540)
        qilin_content = mod.load_sid_map(ROOT / "data/adapted_maps/qilin_content_rq.csv.gz")
        self.assertEqual(len(qilin_content), 20540)
        # Verify replay-table2 CLI help runs cleanly
        proc = subprocess.run(
            [sys.executable, "-m", "sidduet.cli", "replay-table2", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("--include-content-sensitivity", proc.stdout)


if __name__ == "__main__":
    unittest.main()
