#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "bundle_info.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class BundleInfoTest(unittest.TestCase):
    def test_real_repo_version_json(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        proc = run_cli("--version", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["name"], manifest["name"])
        self.assertEqual(data["version"], manifest["version"])
        self.assertEqual(Path(data["root"]).resolve(), ROOT.resolve())
        self.assertTrue(data["manifest_parity"]["ok"])
        self.assertEqual(
            set(data["manifest_parity"]["versions"]),
            {"plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json"},
        )

    def test_changelog_limit_json(self) -> None:
        items = [f"Change {number}." for number in range(1, 7)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text('{"name":"z80-skills","version":"1.0.0"}')
            (root / "CHANGELOG.md").write_text(
                "## [Unreleased]\n\n### Fixed\n" + "".join(f"- {item}\n" for item in items)
                + "\n## [1.0.0]\n\n### Added\n- Older release.\n", encoding="utf-8",
            )
            proc = run_cli("--root", str(root), "--changelog", "--limit", "5", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        changelog = json.loads(proc.stdout)["changelog"]
        self.assertTrue(changelog["available"])
        self.assertEqual(changelog["shown_entries"], 5)
        self.assertEqual(changelog["total_entries"], len(items))
        self.assertTrue(changelog["truncated"])
        self.assertEqual(changelog["sections"], [{
            "heading": "[Unreleased]",
            "subsections": [{"heading": "Fixed", "entries": items[:5]}],
        }])

    def test_empty_unreleased_does_not_hide_latest_release(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text('{"name":"z80-skills","version":"1.0.0"}', encoding="utf-8")
            (root / "CHANGELOG.md").write_text(
                "## [Unreleased]\n\n## [1.0.0]\n\n### Added\n\n- Latest change.\n"
                "\n## [0.9.0]\n\n### Added\n\n- Older change.\n",
                encoding="utf-8",
            )
            proc = run_cli("--root", str(root), "--changelog", "--commits", "0")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("Latest change.", proc.stdout)
            self.assertNotIn("Older change.", proc.stdout)

    def test_real_repo_changelog_all_no_commits(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        proc = run_cli("--changelog", "--all", "--commits", "0")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(
            "## [Unreleased]" in proc.stdout
            or f"## [{manifest['version']}]" in proc.stdout,
            proc.stdout,
        )
        # Match the actual latest section even when it contains no pending changes.
        markdown = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        latest = markdown.split("\n## ", 2)[1]
        for line in latest.splitlines():
            if line.startswith("- "):
                self.assertIn(line[2:], proc.stdout)
        self.assertNotIn("more entries; pass --all", proc.stdout)
        self.assertNotIn("Recent commits (git):", proc.stdout)

    def test_temp_root_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text(
                json.dumps({"name": "z80-skills", "version": "1.2.3"}),
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [1.2.3]\n\n### Added\n\n- First item.\n",
                encoding="utf-8",
            )

            proc_json = run_cli("--root", str(root), "--version", "--json")
            self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
            data = json.loads(proc_json.stdout)
            self.assertIsNone(data["git"])
            self.assertEqual(data["recent_commits"], [])
            self.assertTrue(data["manifest_parity"]["ok"])

            proc_human = run_cli("--root", str(root), "--version")
            self.assertEqual(proc_human.returncode, 0, proc_human.stderr)
            self.assertIn("z80-skills 1.2.3", proc_human.stdout)
            self.assertIn("git: unavailable", proc_human.stdout)
            self.assertNotIn("warning: manifest version mismatch", proc_human.stdout)

    def test_temp_root_manifest_version_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text(
                json.dumps({"name": "z80-skills", "version": "1.2.3"}),
                encoding="utf-8",
            )
            (root / "gemini-extension.json").write_text(
                json.dumps({"name": "z80-skills", "version": "1.2.0"}),
                encoding="utf-8",
            )

            proc_json = run_cli("--root", str(root), "--version", "--json")
            self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
            data = json.loads(proc_json.stdout)
            self.assertFalse(data["manifest_parity"]["ok"])

            proc_human = run_cli("--root", str(root), "--version")
            self.assertEqual(proc_human.returncode, 0, proc_human.stderr)
            self.assertIn("warning: manifest version mismatch", proc_human.stdout)

    def test_temp_root_missing_changelog_no_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text(
                json.dumps({"name": "z80-skills", "version": "0.1.0"}),
                encoding="utf-8",
            )
            proc = run_cli("--root", str(root), "--changelog", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["changelog"]["available"])
            self.assertEqual(data["changelog"]["sections"], [])

            proc_human = run_cli("--root", str(root), "--changelog")
            self.assertEqual(proc_human.returncode, 0, proc_human.stderr)
            self.assertIn("changelog: unavailable", proc_human.stdout)

    def test_skill_entrypoints_wire_version_and_changelog(self) -> None:
        for name in ("route-z80", "shrink-z80", "optimize-z80", "audit-z80"):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("scripts/bundle_info.py", text, name)
            self.assertIn("version", text, name)
            self.assertIn("changelog", text, name)

        route_text = (ROOT / "skills" / "route-z80" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertLessEqual(len(route_text.split()), 650)


if __name__ == "__main__":
    unittest.main()
