import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("asm_callgraph.py")


class AsmCallgraphTest(unittest.TestCase):
    def test_conditional_edges_use_real_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "target" / "project"
            root.mkdir(parents=True)
            (root / "demo.asm").write_text(
                "start:\n  call nz,target\n  jp c,done\n",
                encoding="utf-8",
            )
            (root / ".claude" / "worktrees" / "dup").mkdir(parents=True)
            (root / ".claude" / "worktrees" / "dup" / "ghost.asm").write_text(
                "ghost:\n  call phantom\n",
                encoding="utf-8",
            )
            out = subprocess.check_output(
                [sys.executable, str(MODULE), str(root)],
                text=True,
            )
            self.assertIn("start --call--> target", out)
            self.assertIn("start --jp--> done", out)
            self.assertNotIn("--call--> nz", out)
            self.assertNotIn("phantom", out)

    def test_ignores_build_equ_strings_and_preserves_parent_across_local_labels_and_listings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build").mkdir()
            (root / "build" / "gen.asm").write_text("gen:\n  call ignored\n", encoding="utf-8")
            (root / "app.asm").write_text(
                "main:\n"
                "  defm \"call fake_in_string\"\n"
                "CONST_SYM: equ 42\n"
                ".local_loop:\n"
                "  call helper\n",
                encoding="utf-8",
            )
            (root / "app.lst").write_text("  12  8000  CD 00 81  lst_entry:\n  13  8003  CD 10 81  call lst_sub\n", encoding="utf-8")
            out = subprocess.check_output([sys.executable, str(MODULE), str(root)], text=True)
            self.assertIn("main --call--> helper", out)
            self.assertNotIn(".local_loop --call-->", out)
            self.assertNotIn("fake_in_string", out)
            self.assertNotIn("CONST_SYM", out)
            self.assertNotIn("build/gen.asm", out)
            self.assertIn("lst_entry --call--> lst_sub", out)

    def test_single_file_is_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.asm"
            path.write_text("start:\n  call target\n", encoding="utf-8")
            out = subprocess.check_output([sys.executable, str(MODULE), str(path)], text=True)
            self.assertEqual(out, "demo.asm:2 start --call--> target\n")
            source = path.rename(path.with_suffix(".c"))
            proc = subprocess.run([sys.executable, str(MODULE), str(source)], text=True, capture_output=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("C source is not supported", proc.stderr)


if __name__ == "__main__":
    unittest.main()
