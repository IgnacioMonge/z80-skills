import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("pattern_scan.py")

class PatternScanTest(unittest.TestCase):
    def test_detects_abi_and_hardware_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo.c").write_text(
                "#pragma output CRT_ORG_CODE = 32768\n"
                "void __z88dk_fastcall foo(unsigned char a) { __asm\nout (254), a\n__endasm; }\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(root), "--limit-total", "20"], text=True)
            self.assertIn("c_fastcall", out)
            self.assertIn("c_pragma_output", out)
            self.assertIn("asm_border_beeper", out)

    def test_scopes_comments_and_ignores_build_dirs_and_false_positives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build").mkdir()
            (root / "build" / "gen.asm").write_text("  lddr\n", encoding="utf-8")
            (root / "helper.c").write_text(
                "// out (0xfe), a in a comment; ld (arr+1), a\n"
                "static void inline_target(void) {}\n"
                "void entry(void) { __asm\ncall _inline_target\n__endasm; }\n",
                encoding="utf-8",
            )
            (root / "loop.asm").write_text(
                "  call work ; comment\n"
                "  ret nz\n"
                "  ld (ix+1),a\n"
                "  ld (patch+1),a\n"
                "  lddr\n"
                "  ld bc,$fffd\n"
                "  out (c),a\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(root)], text=True)
            self.assertNotIn("build/gen.asm", out)
            self.assertNotIn("asm_border_beeper", out)
            self.assertNotIn("asm_tail_call", out)
            self.assertNotIn("c_unused_static_fn", out)
            self.assertIn("asm_block_repeat", out)
            self.assertIn("asm_smc_marker", out)
            self.assertNotIn("ld (ix+1)", out)
            self.assertIn("asm_ay_ports", out)

if __name__ == "__main__":
    unittest.main()
