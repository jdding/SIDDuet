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

    def test_two_column_map_matches_explicit_dataset(self):
        expected = API["compare"](self.folder, 2, None)
        path = self.folder / "map.csv"
        path.write_text("item_id,sid\na,X\nb,X\nc,Y\n")
        self.assertEqual(API["compare"](self.folder, 2, None), expected)
        with self.assertRaisesRegex(ValueError, "requires dataset"):
            API["maps"]["load_sid_map"](path)

    def test_six_item_catalog_uses_complete_tokens(self):
        catalog = self.folder / "catalog"
        runpy.run_path(str(SCORER / "example_catalog.py"))["create"](catalog)
        shutil.copyfile(catalog / "map.csv", self.folder / "map.csv")
        clicks = self.folder / "clicks.jsonl"
        row = dict(task="search", target="a", codes=[dict(id=[0], logp=0)])
        clicks.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "candidate code missing"):
            API["compare"](self.folder, 1, self.output)
        self.assertFalse(self.output.exists())
        row["codes"][0]["id"] = [0, 0]
        clicks.write_text(json.dumps(row))
        API["compare"](self.folder, 1, self.output)
        code = json.loads(self.output.read_text())["codes"][0]
        self.assertEqual(code["id"], "[0,0]")
        self.assertEqual(code["members"], [dict(id="a", pool=1, task=1)])

    def test_dataset_must_be_unambiguous_and_match(self):
        header = "dataset,item_id,role,count\n"
        for mapping, rows, error in [
            ("item_id,sid\na,X\n", "d,a,search,1\ne,a,rec,1\n", "one dataset"),
            ("item_id,sid\na,X\n", "d,a,search,1\n ,a,rec,1\n", "blank dataset"),
            ("item_id,sid\na,X\n", "", "at least one observation"),
            ("item_id,sid\na,X\n", "d,b,search,1\n", "item missing"),
            ("dataset,item_id,sid\nd,a,X\n", "e,a,search,1\n", "one dataset"),
            ("dataset,item_id,sid\nd,a,X\ne,b,Y\n", "d,a,search,1\n", "one dataset"),
        ]:
            with self.subTest(mapping=mapping, rows=rows):
                (self.folder / "map.csv").write_text(mapping)
                (self.folder / "counts.csv").write_text(header + rows)
                with self.assertRaisesRegex(ValueError, error):
                    API["compare"](self.folder, 1, self.output)
                self.assertFalse(self.output.exists())

    def test_bad_two_column_maps_fail_before_export(self):
        for rows, error in [
            ("", "at least one item"), ("a,X\na,X\n", "duplicate"),
            (" ,X\n", "blank item_id"), ("a, \n", "empty or blank"),
            ("a,[true]\n", "SID tokens"), ("a,X,Y\n", "column count"),
        ]:
            with self.subTest(rows=rows):
                (self.folder / "map.csv").write_text("item_id,sid\n" + rows)
                with self.assertRaisesRegex(ValueError, error):
                    API["compare"](self.folder, 1, self.output)
                self.assertFalse(self.output.exists())

    def test_bad_last_row_leaves_no_export(self):
        with (self.folder / "clicks.jsonl").open("a") as clicks:
            print('{"task":"rec","target":"c","codes":[{"id":"missing","logp":0}]}', file=clicks)
        with self.assertRaisesRegex(ValueError, "Row 3: candidate code missing"):
            API["compare"](self.folder, 1, self.output)
        self.assertFalse(self.output.exists())
