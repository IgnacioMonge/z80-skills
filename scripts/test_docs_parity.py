#!/usr/bin/env python3
import json
from pathlib import Path
import re
import unicodedata
import unittest


ROOT = Path(__file__).resolve().parents[1]
SHRINK_AGENT_DIR = ROOT / "tools" / "shrink-agent"
TRAMAZX_DIR = ROOT / "tools" / "tramazx"
LANG_FILES = (
    ("en", "README.md"),
    ("es", "README.es.md"),
    ("fr", "README.fr.md"),
    ("de", "README.de.md"),
    ("ru", "README.ru.md"),
    ("zh-CN", "README.zh-CN.md"),
    ("ja", "README.ja.md"),
)
HOSTS = ("Codex", "Claude Code", "Gemini / Antigravity", "Grok Build")
ALL_SKILLS = (
    "workflow",
    "route-z80",
    "send-bridgezx",
    "develop-z80",
    "document-z80",
    "port-spectranext",
    "debug-z80",
    "audit-z80",
    "organize-z80",
    "shrink-z80",
    "optimize-z80",
)

LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
TOP_H2_RE = re.compile(r"^##\s+(.+)$")


def strip_fenced_blocks(text: str) -> str:
    kept: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if fence is None:
                fence = marker
                continue
            if fence == marker:
                fence = None
                continue
        if fence is None:
            kept.append(line)
    return "\n".join(kept)


def github_slug(heading: str) -> str:
    cleaned = heading.replace("`", "")
    chars: list[str] = []
    for ch in cleaned.lower():
        if ch in {"-", "_"}:
            chars.append(ch)
        elif ch == " ":
            chars.append("-")
        else:
            cat = unicodedata.category(ch)
            if cat.startswith(("L", "N")):
                chars.append(ch)
    return "".join(chars)


def collect_heading_slugs(text: str) -> set[str]:
    stripped = strip_fenced_blocks(text)
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for line in stripped.splitlines():
        match = HEADING_RE.match(line)
        if not match:
            continue
        base = github_slug(match.group(2))
        idx = counts.get(base, 0)
        counts[base] = idx + 1
        slugs.add(base if idx == 0 else f"{base}-{idx}")
    return slugs


def top_h2_headings(text: str) -> list[str]:
    stripped = strip_fenced_blocks(text)
    return [
        m.group(1).strip()
        for line in stripped.splitlines()
        if (m := TOP_H2_RE.match(line)) is not None
    ]


class DocsParityTest(unittest.TestCase):
    def test_all_multilingual_readmes_exist_and_are_nonempty(self) -> None:
        for base_dir in (ROOT, SHRINK_AGENT_DIR):
            for lang, filename in LANG_FILES:
                path = base_dir / filename
                self.assertTrue(path.is_file(), f"Missing {lang} README: {path}")
                content = path.read_text(encoding="utf-8")
                self.assertGreater(len(content.strip()), 200, path)

    def test_all_local_links_and_internal_anchors_resolve(self) -> None:
        slug_cache: dict[Path, set[str]] = {}
        for base_dir in (ROOT, SHRINK_AGENT_DIR, TRAMAZX_DIR):
            for lang, filename in LANG_FILES:
                if base_dir == TRAMAZX_DIR and lang not in {"en", "es"}:
                    continue
                doc_path = base_dir / filename
                text = strip_fenced_blocks(doc_path.read_text(encoding="utf-8"))
                targets = LINK_RE.findall(text)
                for target in targets:
                    if re.match(r"^[a-z]+://|^mailto:", target):
                        continue
                    rel_part, _, anchor = target.partition("#")
                    resolved_target = (
                        doc_path
                        if not rel_part
                        else (doc_path.parent / rel_part).resolve()
                    )
                    self.assertTrue(
                        resolved_target.is_file(),
                        f"Broken relative link in {doc_path}: {target}",
                    )
                    if anchor:
                        if resolved_target not in slug_cache:
                            slug_cache[resolved_target] = collect_heading_slugs(
                                resolved_target.read_text(encoding="utf-8")
                            )
                        self.assertIn(
                            anchor,
                            slug_cache[resolved_target],
                            f"Broken anchor #{anchor} in {doc_path} -> {target}",
                        )

    def test_language_switchers_and_tool_crosslinks_are_complete(self) -> None:
        all_filenames = [filename for _, filename in LANG_FILES]
        for _, filename in LANG_FILES:
            root_doc = (ROOT / filename).read_text(encoding="utf-8")
            for sibling in all_filenames:
                if sibling == filename:
                    continue
                self.assertIn(f"({sibling})", root_doc, (filename, sibling))
            self.assertIn(f"(tools/shrink-agent/{filename})", root_doc, filename)
            guide = filename if (TRAMAZX_DIR / filename).is_file() else "README.md"
            self.assertIn(f"(tools/tramazx/{guide})", root_doc, filename)

            tool_doc = (SHRINK_AGENT_DIR / filename).read_text(encoding="utf-8")
            for sibling in all_filenames:
                if sibling == filename:
                    continue
                self.assertIn(f"({sibling})", tool_doc, (filename, sibling))
            self.assertIn(f"(../../{filename})", tool_doc, filename)

    def test_root_readmes_share_structure_version_hosts_and_skills(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        version = manifest["version"]
        en_h2 = top_h2_headings((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(en_h2), 14)

        for lang, filename in LANG_FILES:
            text = (ROOT / filename).read_text(encoding="utf-8")
            h2_list = top_h2_headings(text)
            self.assertEqual(
                len(h2_list),
                len(en_h2),
                f"{filename} ({lang}) has {len(h2_list)} H2 sections vs {len(en_h2)} in README.md",
            )
            self.assertIn(version, text, filename)
            for host in HOSTS:
                self.assertIn(host, text, (filename, host))
            for skill in ALL_SKILLS:
                self.assertIn(skill, text, (filename, skill))

    def test_tramazx_guides_share_commands_and_asm(self) -> None:
        en = (TRAMAZX_DIR / "README.md").read_text(encoding="utf-8")
        es = (TRAMAZX_DIR / "README.es.md").read_text(encoding="utf-8")
        self.assertIn("(README.es.md)", en)
        self.assertIn("(README.md)", es)
        for language in ("powershell", "asm"):
            blocks = re.compile(rf"^```{language}\n(.*?)^```", re.M | re.S)
            self.assertTrue(blocks.findall(en), language)
            self.assertEqual(blocks.findall(en), blocks.findall(es), language)

    def test_shrink_agent_readmes_share_structure_and_key_config(self) -> None:
        en_h2 = top_h2_headings(
            (SHRINK_AGENT_DIR / "README.md").read_text(encoding="utf-8")
        )
        self.assertEqual(len(en_h2), 6)

        for lang, filename in LANG_FILES:
            text = (SHRINK_AGENT_DIR / filename).read_text(encoding="utf-8")
            h2_list = top_h2_headings(text)
            self.assertEqual(
                len(h2_list),
                len(en_h2),
                f"tools/shrink-agent/{filename} ({lang}) section count mismatch",
            )
            self.assertIn("[[verify.ticks]]", text, filename)
            self.assertIn("agent.provider", text, filename)


if __name__ == "__main__":
    unittest.main()
