import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from map_hotspots import estimate_sizes, parse_map

MODULE = Path(__file__).with_name("map_hotspots.py")


class MapHotspotsTest(unittest.TestCase):
    def scan(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "assets.map"
            path.write_text(source, encoding="utf-8")
            syms, _, _, tails = parse_map(path)
            return estimate_sizes(syms, tails)

    def test_large_asset_uses_its_section_tail(self):
        rows = self.scan(
            "large_asset = $8000 ; addr, public, , assets, rodata_assets,\n"
            "other_section = $8100 ; addr, public, , code, code_user,\n"
            "__rodata_assets_tail = $A400 ; const, public, def, , ,\n"
            "__code_user_tail = $8120 ; const, public, def, , ,\n"
        )
        self.assertEqual(
            {row["name"]: row["size_est"] for row in rows},
            {"large_asset": 9216, "other_section": 32},
        )

    def test_large_adjacent_symbol_span_is_retained(self):
        rows = self.scan(
            "large_asset = $8000 ; addr, public, , assets, rodata_assets,\n"
            "next_asset = $A000 ; addr, public, , assets, rodata_assets,\n"
        )
        self.assertEqual([(row["name"], row["size_est"]) for row in rows],
                         [("large_asset", 8192)])

    def test_adjacent_symbol_does_not_extend_beyond_section_tail(self):
        rows = self.scan(
            "asset = $8000 ; addr, public, , assets, rodata_assets,\n"
            "outside = $A800 ; addr, public, , assets, rodata_assets,\n"
            "__rodata_assets_tail = $A400 ; const, public, def, , ,\n"
        )
        self.assertEqual([(row["name"], row["size_est"]) for row in rows],
                         [("asset", 9216)])

    def test_large_generic_span_is_reported_as_approximate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "assets.map"
            path.write_text("8000 large_asset\nA400 next_asset\n", encoding="utf-8")
            payload = json.loads(subprocess.check_output(
                [sys.executable, str(MODULE), str(path), "--json"], text=True,
            ))
        self.assertEqual(payload["top"][0]["size_est"], 9216)
        self.assertTrue(any("approximate" in warning for warning in payload["warnings"]))

    def test_public_precedes_local_parses_sdcc_noi_and_warns_missing_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mixed.map"
            path.write_text(
                "local_alias = $8000 ; addr, local, , mod, code_user,\n"
                "_public_fn = $8000 ; addr, public, , mod, code_user,\n"
                "_last_fn = $8040 ; addr, public, , mod, code_user,\n",
                encoding="utf-8",
            )
            payload = json.loads(subprocess.check_output(
                [sys.executable, str(MODULE), str(path), "--json"], text=True,
            ))
            self.assertEqual(payload["top"][0]["name"], "_public_fn")
            self.assertTrue(any("without section tail" in w for w in payload["warnings"]))
            noi = Path(tmp) / "game.noi"
            noi.write_text("DEF _fn1 0x8000\nDEF _fn2 0x8100\n", encoding="utf-8")
            noi_payload = json.loads(subprocess.check_output(
                [sys.executable, str(MODULE), str(noi), "--json"], text=True,
            ))
            self.assertEqual(noi_payload["top"][0]["name"], "_fn1")
            self.assertEqual(noi_payload["top"][0]["size_est"], 256)


if __name__ == "__main__":
    unittest.main()
