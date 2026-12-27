"""Focused freshness regressions; no toolchain required."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "artifact_freshness.py"


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("app/Makefile", "all:\n")
        self.write("app/main.c", "int main(void) { return 0; }\n")
        self.write("app/build/out.map", "__CODE_head = $8000 ;\n", 10)

    def write(self, name, text, delta=0):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="ascii")
        os.utime(path, (1700000000 + delta, 1700000000 + delta))

    def check(self, target=".", expected=1):
        cp = subprocess.run([sys.executable, str(SCRIPT), str(self.root / target)],
                            capture_output=True, text=True)
        self.assertEqual(cp.returncode, expected, cp.stdout + cp.stderr)
        return cp.stdout.replace("\\", "/")

    def test_make_dependency_in_sibling_directory(self):
        self.write("app/Makefile", "build/out.map: main.c ../include/shared.h\n")
        self.write("include/shared.h", "#define VALUE 2\n", 20)
        self.assertIn("shared.h", self.check())
        self.assertIn("shared.h", self.check("app"))

    def test_named_build_inputs_follow_transitive_dependencies(self):
        for name in ("zproject.lst", "project.lk"):
            with self.subTest(name=name):
                self.write(f"app/{name}", "../library/build.mk\n")
                self.write("library/build.mk", "shared.c\n")
                self.write("library/shared.c", '#include "detail.h"\n')
                self.write("library/detail.h", "#define VALUE 2\n", 20)
                out = self.check("app")
                self.assertIn("STALE build/out.map", out)
                self.assertIn("caused_by=", out)
                self.assertIn("detail.h", out)
                self.assertNotIn("verdict: FRESH", out)
                self.write("library/detail.h", "#define VALUE 2\n")
                self.assertIn("verdict: FRESH", self.check("app", expected=0))
                (self.root / "app" / name).unlink()

    def test_project_list_tracks_newer_external_source_for_binary(self):
        self.write("app/zproject.lst", "main.c\n../shared.c\n")
        self.write("shared.c", "int shared;\n", 20)
        self.write("app/build/out.bin", "BINARY", 10)
        out = self.check("app")
        self.assertIn("STALE build/out.bin", out)
        self.assertIn("shared.c", out)
        self.assertIn("verdict: STALE", out)

    def test_named_build_input_mtime_counts_but_generic_listings_remain_artifacts(self):
        self.write("app/zproject.lst", "main.c\n", 20)
        self.assertIn("caused_by=zproject.lst", self.check("app"))
        self.write("app/zproject.lst", "main.c\n")
        self.write("app/build/generated.lst", "../missing.c\n", 10)
        self.write("app/build/generated.lk", "../missing.c\n", 10)
        out = self.check("app", expected=0)
        self.assertIn("artifacts: 3", out)
        self.assertIn("FRESH build/generated.lst", out)
        self.assertIn("FRESH build/generated.lk", out)

    def test_source_include_reaches_another_unit_transitively(self):
        self.write("app/main.c", '#include "../library/shared.h"\n')
        self.write("library/Makefile", "all:\n")
        self.write("library/shared.h", '#include "detail.h"\n')
        self.write("library/detail.h", "#define VALUE 2\n", 20)
        self.assertIn("detail.h", self.check("app"))

    def test_output_directory_above_project_is_not_part_of_the_build(self):
        self.write("tmp/project/Makefile", "all:\\n")
        self.write("tmp/project/main.asm", "ret\\n", 20)
        self.write("tmp/project/build/out.map", "__CODE_head = $8000 ;\\n", 10)
        out = self.check("tmp/project")
        self.assertIn("STALE build/out.map", out)
        self.assertIn("caused_by=main.asm", out)

    def test_direct_output_scope_does_not_turn_generated_asm_into_source(self):
        self.write("app/build/main.asm", "ret\\n")
        self.assertIn("NO_SOURCES", self.check("app/build"))

    def test_explicit_generated_asm_input_tracks_transitive_dependencies(self):
        for suffix in ("inc", "asm"):
            with self.subTest(suffix=suffix):
                self.write("app/main.asm", f'include "../library/build/generated.{suffix}"\n')
                self.write(f"library/build/generated.{suffix}", 'incbin "payload.bin"\n')
                self.write("library/build/payload.bin", "PAYLOAD", 20)
                out = self.check("app")
                self.assertIn("STALE build/out.map", out)
                self.assertIn("payload.bin", out)
                self.write("library/build/payload.bin", "PAYLOAD")
                self.assertIn("verdict: FRESH", self.check("app", expected=0))
                (self.root / "library/build/payload.bin").unlink()
                self.assertIn("UNKNOWN", self.check("app"))

    def test_unowned_shared_source_is_not_assumed_unrelated(self):
        self.write("include/shared.h", "#define VALUE 2\n", 20)
        self.assertIn("shared.h", self.check())

    def test_independent_marked_unit_stays_unrelated(self):
        self.write("other/Makefile", "all:\n")
        self.write("other/main.c", "int other;\n", 20)
        self.assertIn("verdict: FRESH", self.check(expected=0))

    def test_unresolved_cross_unit_dependency_cannot_prove_freshness(self):
        self.write("app/Makefile", "build/out.map: main.c ../missing/shared.h\n")
        self.assertNotIn("verdict: FRESH", self.check("app"))

    def test_old_declared_dependency_can_prove_freshness(self):
        self.write("app/main.c", '#include "../include/shared.h"\n')
        self.write("include/shared.h", "#define VALUE 2\n")
        self.assertIn("verdict: FRESH", self.check("app", expected=0))

    def test_dynamic_cross_unit_path_requires_resolved_evidence(self):
        self.write("app/Makefile", "build/out.map: $(SHARED)/shared.h\n")
        self.assertIn("UNKNOWN", self.check("app"))

    def test_explicit_external_include_directory_tracks_angle_include(self):
        self.write("app/Makefile", "CPPFLAGS += -I../library/include\nall:\n")
        self.write("app/main.c", "#include <shared.h>\n#include <stdio.h>\n")
        self.write("library/Makefile", "all:\n")
        self.write("library/include/shared.h", "#define VALUE 2\n", 20)
        self.assertIn("shared.h", self.check("app"))
        self.write("library/include/shared.h", "#define VALUE 2\n")
        self.write("library/include/unused.h", "#define UNUSED 3\n", 20)
        self.assertIn("verdict: FRESH", self.check("app", expected=0))

    def test_staged_generated_sources_keep_artifact_specific_freshness(self):
        self.write("app/generated.h", "/* AUTO-GENERATED -- DO NOT EDIT */\n", 20)
        self.write("app/overlay.ovl", "OVERLAY", 30)
        out = self.check("app")
        self.assertIn("STALE build/out.map", out)
        self.assertIn("FRESH overlay.ovl", out)

    def test_include_search_preserves_declared_directory_order(self):
        self.write("app/Makefile", "CPPFLAGS += -I../z/include -I../a/include\n")
        self.write("app/main.c", "#include <shared.h>\n")
        self.write("z/include/shared.h", "#define VALUE 2\n", 20)
        self.write("a/include/shared.h", "#define VALUE 1\n")
        self.assertIn("z/include/shared.h", self.check("app"))

    def test_elif_branch_tracked_and_makefile_comment_include_ignored(self):
        self.write("app/Makefile", "# include \"nonexistent.h\"\nall:\n")
        self.write("extra/Makefile", "all:\n")
        self.write(
            "app/main.c",
            "#if 0\n#include \"../extra/dead.h\"\n"
            "#elif 1\n#include \"../extra/live_elif.h\"\n"
            "#else\n#include \"../extra/dead_else.h\"\n#endif\n",
        )
        self.write("extra/live_elif.h", "#define X 1\n", 20)
        self.write("extra/dead_else.h", "#define Y 2\n", 20)
        out = self.check("app")
        self.assertIn("STALE build/out.map", out)
        # Make live_elif.h older than out.map while dead_else.h remains newer -> must be FRESH.
        self.write("extra/live_elif.h", "#define X 1\n", 0)
        out = self.check("app", expected=0)
        self.assertIn("verdict: FRESH", out)

    def test_compound_and_unresolved_conditions_keep_possible_dependencies(self):
        self.write("shared.h", "#define VALUE 2\n", 20)
        for condition in (
            "#if 0 || 1", "#if 0 && NEXT || 1", "#ifdef NEXT\n#else", "#if DEBUG\n#elif 1",
            "#if 0 && DEBUG \\\n || 1",
            "#if 0\n#elif 0 && \\\n DEBUG \\\n || NEXT",
        ):
            with self.subTest(condition=condition):
                self.write("app/main.c", f'{condition}\n#include "../shared.h"\n#endif\n')
                out = self.check("app")
                self.assertIn("STALE build/out.map", out)
                self.assertIn("shared.h", out)
        for condition in (
            "#if 0", "#if 0 && NEXT", "#if 0 && (NEXT || DEBUG)",
            "#if 0 \\\n && (NEXT || DEBUG)",
        ):
            with self.subTest(condition=condition):
                self.write("app/main.c", f'{condition}\n#include "../shared.h"\n#endif\n')
                self.assertIn("verdict: FRESH", self.check("app", expected=0))

    def test_missing_touched_does_not_fall_back_to_all_sources(self):
        self.write("app/main.c", "int main(void) { return 0; }\n", 20)
        cp = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.root / "app"), "--touched", str(self.root / "app" / "missing.c")],
            capture_output=True, text=True,
        )
        self.assertNotEqual(cp.returncode, 0)
        self.assertIn("touched_filter: 0 paths", cp.stdout)


if __name__ == "__main__":
    unittest.main()
