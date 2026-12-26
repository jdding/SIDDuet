"""Check the public history-to-beam example against the ranking interface."""

import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/end_to_end"
SCORER = ROOT / "analysis/comparisons"
API = runpy.run_path(str(EXAMPLE / "run.py"))


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "joined.jsonl"
        for name in ("counts.csv", "map.csv", "clicks.jsonl"):
            shutil.copyfile(EXAMPLE / name, self.folder / name)

    def test_export_matches_shipped_scoring_example(self):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(EXAMPLE / "run.py"), "--export", str(self.output)],
            cwd=self.folder,
            check=True,
            text=True,
            capture_output=True,
        )
        self.assertIn("Hit up 1, down 0", result.stdout)
        self.assertIn("Hit up 0, down 1", result.stdout)
        expected = (SCORER / "paired_beams.jsonl").read_text().splitlines()
        actual = self.output.read_text().splitlines()
        self.assertEqual([json.loads(row) for row in actual], [json.loads(row) for row in expected])
        with self.assertRaises(FileExistsError):
            API["compare"](self.folder, 1, self.output)
        self.assertEqual(self.output.read_text().splitlines(), actual)

    def test_multiple_clicks_empty_beam_and_target_outside_catalog(self):
        clicks = self.folder / "clicks.jsonl"
        row = json.loads(clicks.read_text().splitlines()[0])
        rows = [row, dict(row, target="c"), dict(row, target="unknown"), dict(row, codes=[])]
        clicks.write_text("".join(json.dumps(r) + "\n" for r in rows))
        report = API["compare"](self.folder, 1, None)["search"]
        self.assertEqual(report["requests"], 4)
        self.assertEqual(report["target_in_beam"], 2)
        self.assertEqual(report["empty_beams"], 1)
        self.assertEqual(report["hit@1"], dict(pool=0.25, task=0.25, delta=0.0))

    def test_unseen_items_and_token_lists(self):
        (self.folder / "map.csv").write_text("dataset,item_id,sid\nd,a,[1]\nd,b,[1]\n")
        (self.folder / "counts.csv").write_text("dataset,item_id,role,count\nd,a,search,1\n")
        record = dict(task="rec", target="a", codes=[dict(id=[1], logp=0)])
        (self.folder / "clicks.jsonl").write_text(json.dumps(record))
        API["compare"](self.folder, 1, self.output)
        code = json.loads(self.output.read_text())["codes"][0]
        self.assertEqual(code["id"], "[1]")
        self.assertEqual(code["members"][1], dict(id="b", pool=0.25, task=0.25))

    def test_bad_last_row_leaves_no_export(self):
        with (self.folder / "clicks.jsonl").open("a") as clicks:
            print('{"task":"rec","target":"c","codes":[{"id":"missing","logp":0}]}', file=clicks)
        with self.assertRaisesRegex(ValueError, "Row 3: candidate code missing"):
            API["compare"](self.folder, 1, self.output)
        self.assertFalse(self.output.exists())
