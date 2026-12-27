"""Regression checks for first-run workflows and published click counts."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class FirstRunTests(unittest.TestCase):
    def test_subcommand_help_without_extras(self):
        with patch.object(sys, "path", [str(ROOT), *sys.path]):
            from sidduet.cli import COMMANDS

        for command in COMMANDS:
            for flag in ("-h", "--help"):
                with self.subTest(command=command, flag=flag):
                    result = subprocess.run(
                        [sys.executable, "-B", "-S", "-m", "sidduet.cli", command, flag],
                        cwd=ROOT, text=True, capture_output=True, check=True, timeout=20,
                    )
                    self.assertIn("--help", result.stdout)
                    if command == "verify-table2":
                        self.assertNotIn("dataset,mapping,groups", result.stdout)
                        self.assertNotIn("Verified 12 means", result.stderr)
                    elif command in ("calibrate", "inspect-groups"):
                        self.assertIn("--role-counts", result.stdout)
                    elif command == "compare-catalogs":
                        self.assertIn("--depth", result.stdout)

    def test_calibration_extras_still_required_for_execution(self):
        for command in ("calibrate", "inspect-groups", "compare-catalogs"):
            with self.subTest(command=command):
                result = subprocess.run(
                    [sys.executable, "-B", "-S", "-m", "sidduet.cli", command],
                    cwd=ROOT, text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(".[calibration]", result.stderr)

    def test_replay_dependencies_follow_input(self):
        main = runpy.run_path(str(ROOT / "scripts/replay_table2.py"))["main"]
        for dataset, dependency in (("kuaisar", "pandas"), ("qilin", "pyarrow")):
            with self.subTest(dataset=dataset), tempfile.TemporaryDirectory() as folder:
                base = [
                    "replay-table2", "--dataset", dataset,
                    "--out-csv", str(Path(folder) / "out.csv"),
                    "--out-json", str(Path(folder) / "out.json"),
                ]
                run_script = Mock()
                numpy_only = {"find_spec": {"numpy": object()}.get, "run_script": run_script}
                with patch.dict(main.__globals__, numpy_only):
                    errors = io.StringIO()
                    with patch.object(sys, "argv", base + ["--provider-root", folder]), redirect_stderr(errors):
                        with self.assertRaises(SystemExit):
                            main()
                    self.assertIn(dependency, errors.getvalue())
                    self.assertIn(".[provider]", errors.getvalue())
                    run_script.assert_not_called()
                    with patch.object(sys, "argv", base + ["--role-counts", "counts.csv"]), redirect_stdout(io.StringIO()):
                        main()
                    run_script.assert_called_once()
                    self.assertEqual(run_script.call_args.args[0], "calibrate_task_allocation.py")

    def test_qilin_content_map_requires_pyarrow(self):
        main = runpy.run_path(str(ROOT / "scripts/build_content_only_maps.py"))["main"]
        argv = ["build-content-maps", "--qilin-root", "data", "--qilin-cohort", "cohort.csv",
                "--out-qilin", "map.csv.gz"]
        errors = io.StringIO()
        with patch.dict(main.__globals__, find_spec={"numpy": object()}.get), patch.object(sys, "argv", argv):
            with redirect_stderr(errors), self.assertRaises(SystemExit):
                main()
        self.assertIn("pyarrow", errors.getvalue())
        self.assertIn(".[provider]", errors.getvalue())

    def test_summary_and_json(self):
        command = [sys.executable, "-B", "-m", "sidduet.cli", "verify-comparisons"]
        data = json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
        self.assertEqual(data["ranking"]["totals"], {
            "all": 755179, "catalog": 44902, "shared": 43256, "beam": 28974,
            "different_top10": 44633, "changed": 371,
        })
        summary = subprocess.check_output(command + ["--summary"], cwd=ROOT, text=True)
        for phrase in ("755,179", "44,902", "28,974", "44,633", "371", "301",
                       "35 hits gained, 35 lost", "2.92%", "2.67%", "0.008504", "2,888"):
            self.assertIn(phrase, summary)

    def test_daily_counts_must_agree(self):
        rank_checks = runpy.run_path(str(ROOT / "analysis/comparisons/verify_results.py"))["rank_checks"]
        for scope in ("different_top10", "beam"):
            study = json.loads((ROOT / "reports/comparisons/rank_clicks.json").read_text())
            study["daily"]["search-29"][scope]["events"] -= 1
            with patch.dict(rank_checks.__globals__, load=lambda path: study):
                with self.assertRaisesRegex(ValueError, scope):
                    rank_checks()


class ReleaseInventoryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.inventory = runpy.run_path(str(ROOT / "scripts/validate_release.py"))["inventory_issues"]
        self.inventory.__globals__["ROOT"] = self.root
        files = {
            "README.md": "example",
            "weights/unisar_kuaisar_v1/CHECKPOINT.json": '{"parts": []}',
            "RELEASE_STATUS.json": '{"version":"1","release_tag":"v1"}',
        }
        rows = []
        for name, contents in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
            rows.append(dict(path=name, bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        inventory = dict(release_version="1", release_tag="v1", files=rows,
                         counts=dict(files=len(rows), bytes=sum(row["bytes"] for row in rows)))
        (self.root / "PACKAGE_MANIFEST.json").write_text(json.dumps(inventory))
        (self.root / "CHECKSUMS.sha256").write_text(
            "".join(f"{row['sha256']}  {row['path']}\n" for row in rows)
        )

    def test_local_paths_warn_or_fail_strictly(self):
        self.assertEqual(self.inventory(strict=True), [])
        (self.root / ".venv").mkdir()
        (self.root / ".DS_Store").touch()
        (self.root / "notes.md").touch()
        warnings = io.StringIO()
        with redirect_stderr(warnings):
            self.assertEqual(self.inventory(), [])
        errors = self.inventory(strict=True)
        for name in (".venv/", ".DS_Store", "notes.md"):
            self.assertIn(name, warnings.getvalue())
            self.assertIn("unexpected_path:" + name, errors)

    def test_modified_or_missing_files_always_fail(self):
        readme = self.root / "README.md"
        readme.write_text("changed")
        for strict in (False, True):
            self.assertIn("integrity_mismatch:README.md", self.inventory(strict=strict))
        readme.rename(self.root / "moved.md")
        for strict in (False, True):
            self.assertIn("missing_file:README.md", self.inventory(strict=strict))


if __name__ == "__main__":
    unittest.main()
