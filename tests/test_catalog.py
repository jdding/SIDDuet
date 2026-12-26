"""Own-data interface, stage semantics and validation guards."""
import gzip
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "analysis/comparisons" / (name + ".py"))
    lib = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    return lib


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Needs the calibration extra")
class TestCatalog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "study"
        module("example_catalog").create(self.folder)
        self.c = module("catalog")

    def analyze(self):
        return self.c.analyze(self.folder, self.folder / "map.csv", depth=1, draws=200, seed=7)

    def edit(self, **kwargs):
        file = self.folder / "audit.jsonl"
        rows = file.read_text().splitlines()
        rows[0] = json.dumps({**json.loads(rows[0]), **kwargs})
        file.write_text("\n".join(rows) + "\n")

    def test_own_map(self):
        result = self.analyze()
        self.assertEqual(result,self.analyze())
        a,b,c,d = result["stages"].values()
        self.assertEqual([x["items"] for x in (a,b,c,d)], [6,6,4,4])
        for role in ("search","rec"):
            self.assertLess(b[role]["n"],a[role]["n"])
            self.assertEqual(b[role]["n"],d[role]["n"])
            self.assertEqual(c[role]["n"],d[role]["n"])
        for k, v in result["contrasts"].items():
            self.assertAlmostEqual(v["change"], result["stages"][k[0]]["gap"]-result["stages"][k[-1]]["gap"])

    def test_gzip_map_matches_plain_csv(self):
        archive = self.folder / "map.csv.gz"
        source = (self.folder / "map.csv").read_bytes()
        archive.write_bytes(gzip.compress(source))
        actual = self.c.analyze(self.folder, archive, depth=1, draws=200, seed=7)
        self.assertEqual(self.analyze(), actual)

    def assert_map_error(self, path, message):
        output = self.folder / "result"
        proc = subprocess.run(
            [
                sys.executable, "-B", self.c.__file__,
                "--input", str(self.folder), "--map", str(path), "--out", str(output),
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn(message, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertFalse(output.exists())

    def test_corrupt_deflate_stream(self):
        archive = self.folder / "map.csv.gz"
        data = bytearray(gzip.compress(b"item_id,sid"))
        # Set the reserved DEFLATE block type just after the valid gzip header.
        data[10] |= 0b110
        archive.write_bytes(data)
        self.assert_map_error(archive, "Cannot decompress the SID map")

    def test_missing_sid_cell(self):
        path = self.folder / "short.csv"
        path.write_text("item_id,sid\na\n")
        self.assert_map_error(path, "Each row needs item_id and sid")

    def test_isolation(self):
        before = self.analyze()
        self.edit(exposed_item_ids=["d","c"])
        after = self.analyze()
        for k in ["catalog_validation","restricted_validation"]:
            self.assertEqual(before[k],after[k])

    def test_duplicate(self):
        self.edit(request_hash="validation-0-0")
        with self.assertRaisesRegex(ValueError,"globally unique"):
            self.analyze()

    def test_overlap(self):
        self.edit(user_hash="validation-2")
        with self.assertRaisesRegex(ValueError,"disjoint"):
            self.analyze()

    def test_time(self):
        self.edit(timestamp_start=1)
        with self.assertRaisesRegex(ValueError,"before"):
            self.analyze()

    def test_collision_free(self):
        with self.assertRaisesRegex(ValueError,"No shared codes"):
            self.c.analyze(self.folder,self.folder/"map.csv")

    def test_bad_list(self):
        self.edit(exposed_item_ids="ab")
        with self.assertRaisesRegex(ValueError,"array"):
            self.analyze()
