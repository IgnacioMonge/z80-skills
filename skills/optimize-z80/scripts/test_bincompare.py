import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("bincompare.py")


class BincompareTest(unittest.TestCase):
    def compare_json(self, before, after):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "before.json", Path(tmp) / "after.json"
            a.write_text(json.dumps(before), encoding="utf-8")
            b.write_text(json.dumps(after), encoding="utf-8")
            return subprocess.check_output(
                [sys.executable, str(MODULE), str(a), str(b)], text=True,
            )

    def test_numeric_keys_added_without_implicit_zero(self):
        self.assertEqual(self.compare_json({}, {"cycles": 49, "bytes": 0}),
                         "bytes: added 0\ncycles: added 49\n")

    def test_numeric_keys_removed_without_implicit_zero(self):
        self.assertEqual(self.compare_json({"cycles": 49, "bytes": 0}, {}),
                         "bytes: removed 0\ncycles: removed 49\n")

    def test_nested_additions_removals_and_existing_numeric_deltas(self):
        out = self.compare_json(
            {"build": {"bytes": 20, "removed": 0, "same": 4}, "ratio": 1.5},
            {"build": {"bytes": 12, "added": 0, "same": 4}, "ratio": 2.0},
        )
        self.assertEqual(out,
                         "build.added: added 0\n"
                         "build.bytes: 20 -> 12 (-8)\n"
                         "build.removed: removed 0\n"
                         "ratio: 1.5 -> 2.0 (+0.5)\n")

    def test_unchanged_numeric_keys_produce_no_output(self):
        self.assertEqual(self.compare_json({"bytes": 0}, {"bytes": 0}), "")

    def test_binary_size_comparison_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "before.bin", Path(tmp) / "after.bin"
            a.write_bytes(b"\xff\x00\x01")
            b.write_bytes(b"\xff")
            out = subprocess.check_output(
                [sys.executable, str(MODULE), str(a), str(b)], text=True,
            )
        self.assertEqual(out, "before.bin: 3\nafter.bin: 1 (-2)\n")

    def test_ignores_booleans_and_flattens_lists(self):
        out = self.compare_json(
            {"ok": False, "items": [10, True, {"sz": 5}]},
            {"ok": True, "items": [8, False, {"sz": 7}]},
        )
        self.assertEqual(out, "items[0]: 10 -> 8 (-2)\nitems[2].sz: 5 -> 7 (+2)\n")


if __name__ == "__main__":
    unittest.main()
