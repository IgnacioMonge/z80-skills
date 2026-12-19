import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("preflight.py")

class PreflightTest(unittest.TestCase):
    def test_detects_abi_and_toolchain_hints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.c").write_text(
                "#pragma output CRT_ORG_CODE = 32768\n"
                "int __z88dk_fastcall foo(int a) { return a; }\n"
                "void bar(void) __naked;\n",
                encoding="utf-8",
            )
            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            self.assertIn("custom-abi", data["abi_hints"])
            self.assertIn("fastcall", data["abi_hints"])
            self.assertIn("naked", data["abi_hints"])
            self.assertIn("z88dk", data["toolchain_hints"])

    def test_freshness_ignores_listing_and_host_python_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src" / "main.c"
            src.parent.mkdir(parents=True)
            src.write_text("int main(void) { return 0; }\n", encoding="utf-8")
            build_dir = root / "build"
            build_dir.mkdir()
            art = build_dir / "app.bin"
            art.write_bytes(b"\xc9")
            lst = root / "src" / "main.lst"
            lst.write_text("0000 C9 RET\n", encoding="utf-8")
            host_py = root / "tools" / "gen.py"
            host_py.parent.mkdir()
            host_py.write_text("print('helper')\n", encoding="utf-8")
            venv_c = root / ".venv" / "pkg" / "mod.c"
            venv_c.parent.mkdir(parents=True)
            venv_c.write_text("int ignored(void) { return 1; }\n", encoding="utf-8")

            now = time.time()
            os.utime(src, (now - 20, now - 20))
            os.utime(art, (now - 10, now - 10))
            os.utime(lst, (now, now))
            os.utime(host_py, (now, now))
            os.utime(venv_c, (now, now))

            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            self.assertEqual(data["freshness"]["status"], "mtime_fresh_or_unknown")
            self.assertEqual(data["freshness"]["newest_source"], "src/main.c")
            self.assertEqual(data["sources"][".c"], 1)

    def test_map_hotspots_folds_local_labels_and_uses_section_tails(self):
        hotspots = Path(__file__).with_name("map_hotspots.py")
        with tempfile.TemporaryDirectory() as tmp:
            map_path = Path(tmp) / "game.map"
            map_path.write_text(
                "_first = $8000 ; addr, public, , m_c, code_compiler, m.c:1\n"
                "l_first_00101 = $8020 ; addr, local, , m_c, code_compiler, m.c:10\n"
                "_last_big = $8040 ; addr, public, , m_c, code_compiler, m.c:30\n"
                "l_last_big_00102 = $8080 ; addr, local, , m_c, code_compiler, m.c:50\n"
                "__code_compiler_tail = $8140 ; const, public, def, , ,\n",
                encoding="utf-8",
            )
            payload = json.loads(
                subprocess.check_output(
                    [sys.executable, str(hotspots), str(map_path), "--json"],
                    text=True,
                )
            )
            by_name = {row["name"]: row["size_est"] for row in payload["top"]}
            self.assertEqual(by_name, {"_last_big": 0x100, "_first": 0x40})

    def test_release_maintainability_surfaces_in_policy_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
            (root / "z80opt.toml").write_text(
                'target = "zx-spectrum"\n\n[constraints]\nmaintainability = "release"\n',
                encoding="utf-8",
            )
            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            for tag in ("interrupt_windows", "smc", "sp_abuse", "undocumented"):
                self.assertIn(tag, data["policy_rejects"])

    def test_avoids_substring_false_positives_and_src_asm_generated_misclassification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "next_frame.c").write_text("int respect = x+3;\n", encoding="utf-8")
            (root / "src" / "fast.asm").write_text("nop\n", encoding="utf-8")
            (root / "build").mkdir()
            snap = root / "build" / "game.sna"
            snap.write_bytes(b"\x00" * 16)
            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            self.assertEqual(data["target"]["target"], "unknown")
            self.assertNotIn("128k-family", data["hardware_hints"])
            self.assertNotIn("transport-io", data["profile_hints"])
            self.assertEqual(data["artifacts"]["generated_asm"], [])
            self.assertEqual(data["freshness"]["newest_artifact"], "build/game.sna")

    def test_detects_next_z80n_and_recommends_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.sh").write_text("zcc +zxn -compiler=sdcc main.c\n", encoding="utf-8")
            (root / "main.c").write_text(
                "/* +zxn build */\n"
                "void fast_leaf(void) __preserves_regs(d, e);\n"
                "#pragma callee_saves fast_leaf\n"
                "int main(void) { return 0; }\n",
                encoding="utf-8",
            )
            (root / "cfg.cfg").write_text("zcc +zxn -compiler=sdcc main.c\n", encoding="utf-8")
            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            self.assertEqual(data["target"]["target"], "next")
            self.assertIn("next", data["content_hints"])
            self.assertIn("preserves-regs", data["abi_hints"])
            self.assertIn("callee-saves", data["abi_hints"])
            refs = {item["ref"] for item in data["recommended_references"]}
            self.assertTrue(
                {"references/z80n-next.md", "references/z88dk-sdcc-abi.md", "references/toolchain.md"}.issubset(refs),
                refs,
            )

    def test_next_hints_take_precedence_over_shared_spectrum_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.asm").write_text(
                "nextreg $07, 0\n  out ($fe), a\n", encoding="utf-8"
            )
            (root / "loader.tap").write_bytes(b"\x00\x00")
            for declared in (None, "zx-spectrum"):
                with self.subTest(declared=declared):
                    if declared:
                        (root / "z80opt.toml").write_text(
                            f'target = "{declared}"\n', encoding="utf-8"
                        )
                    data = json.loads(subprocess.check_output(
                        [sys.executable, str(MODULE), str(root), "--json"], text=True
                    ))
                    self.assertIn("next", data["content_hints"])
                    self.assertIn("zx-spectrum", data["content_hints"])
                    self.assertEqual(data["target"], {
                        "target": declared or "next",
                        "source": "policy" if declared else "hints",
                    })

    def test_next_build_recipe_and_artifact_inventory(self):
        for recipe in ("Makefile", "build.sh"):
            with self.subTest(recipe=recipe), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "build").mkdir()
                (root / "vendor").mkdir()
                (root / "vendor" / "other.map").touch()
                (root / "main.asm").write_text("ret\\n", encoding="utf-8")
                (root / "build" / "loader.tap").touch()
                (root / "build" / "code.asm").touch()
                (root / "build" / "overlay_sizes.json").touch()
                (root / recipe).write_text("zcc +zxn -compiler=sdcc main.asm\\n", encoding="utf-8")
                data = json.loads(subprocess.check_output(
                    [sys.executable, str(MODULE), str(root), "--json"], text=True
                ))
                self.assertEqual(data["target"]["target"], "next")
                self.assertEqual(data["build_hints"]["files"], [recipe])
                self.assertIn("sdcc", data["toolchain_hints"])
                self.assertEqual(data["sources"][".asm"], 1)
                self.assertEqual(data["artifacts"]["maps"], [])
                self.assertEqual(data["artifacts"]["generated_asm"], ["build/code.asm"])
                for key in ("size_reports", "overlay_sizes"):
                    self.assertEqual(data["artifacts"][key], ["build/overlay_sizes.json"])

    def test_inactive_next_recipe_and_generated_asm_do_not_override_classic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tmp").mkdir()
            (root / "tmp" / "old.asm").write_text("nextreg $07, 0\n", encoding="utf-8")
            (root / "Makefile").write_text(
                "# zcc +zxn -compiler=sdcc\nzcc +zx main.c # +zxn disabled\n", encoding="utf-8"
            )
            (root / "build.cmd").write_text("@REM zcc +zxn\n:: zcc +zxn\n", encoding="utf-8")
            data = json.loads(subprocess.check_output(
                [sys.executable, str(MODULE), str(root), "--json"], text=True
            ))
            self.assertEqual(data["target"]["target"], "zx-spectrum")
            self.assertNotIn("next", data["content_hints"])
            self.assertNotIn("sdcc", data["toolchain_hints"])
            self.assertEqual(data["sources"][".asm"], 0)
            self.assertEqual(data["artifacts"]["generated_asm"], ["tmp/old.asm"])

    def test_tramazx_recommends_asset_review(self):
        for name, line in (
            ("Makefile", "PACK = TramaZX.exe"),
            ("read.asm", "call tramazx_compact"),
            ("read.asm", "call dzx0_classic"),
            ("asset.asm", 'incbin "sprites.tzc"'),
        ):
            with self.subTest(line=line), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / name).write_text(line, encoding="ascii")
                data = json.loads(subprocess.check_output([sys.executable, str(MODULE), tmp, "--json"], text=True))
                self.assertIn("compression", data["content_hints"])
                self.assertIn("references/asset-representation.md", {r["ref"] for r in data["recommended_references"]})

    def test_detects_compression_and_bitint_hints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "pack.c").write_text(
                "_BitInt(12) x = 1;\n/* upkr + salvador */\n",
                encoding="utf-8",
            )
            (root / "src" / "pack.asm").write_text("; depack upkr stream via salvador\n  ret\n", encoding="utf-8")
            data = json.loads(subprocess.check_output([sys.executable, str(MODULE), str(root), "--json"], text=True))
            self.assertIn("compression", data["content_hints"])
            self.assertIn("bitint", data["content_hints"])
            refs = {item["ref"] for item in data["recommended_references"]}
            self.assertIn("references/asset-representation.md", refs)
            self.assertIn("references/traps.md", refs)


if __name__ == "__main__":
    unittest.main()
