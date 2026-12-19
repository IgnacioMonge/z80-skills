#!/usr/bin/env python3
"""Report installed z80-skills bundle version, manifest parity, and recent changelog entries."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any


MANIFEST_PATHS = (
    "plugin.json",
    ".codex-plugin/plugin.json",
    "gemini-extension.json",
)
SECTION_RE = re.compile(r"^##\s+(.+)$")
SUBSECTION_RE = re.compile(r"^###\s+(.+)$")
BULLET_RE = re.compile(r"^-\s+(.+)$")


@dataclass
class SectionData:
    heading: str
    subsections: list[dict[str, Any]]
    intro_lines: list[str]


def resolve_default_root() -> Path:
    """Resolve canonical repository root, following symlinks and junctions."""
    return Path(__file__).resolve().parents[1]


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return parsed


def non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return parsed


def read_json_object(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def read_manifest_info(root: Path) -> tuple[str, str, dict[str, Any]]:
    primary = read_json_object(root / "plugin.json")
    name = "unknown"
    version = "unknown"
    if primary is not None:
        raw_name = primary.get("name")
        if isinstance(raw_name, str) and raw_name.strip():
            name = raw_name.strip()
        raw_version = primary.get("version")
        if isinstance(raw_version, str) and raw_version.strip():
            version = raw_version.strip()

    versions: dict[str, str] = {}
    for rel in MANIFEST_PATHS:
        manifest_file = root / rel
        if not manifest_file.is_file():
            continue
        data = read_json_object(manifest_file)
        ver = data.get("version") if data is not None else None
        versions[rel] = ver.strip() if isinstance(ver, str) and ver.strip() else "unknown"

    parity_ok = (
        version != "unknown"
        and bool(versions)
        and all(found == version for found in versions.values())
    )
    return name, version, {"ok": parity_ok, "versions": versions}


def _run_git(root: Path, *args: str) -> str | None:
    if shutil.which("git") is None:
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def read_git_info(root: Path, commit_count: int) -> tuple[dict[str, Any] | None, list[str]]:
    if not (root / ".git").exists():
        return None, []
    commit = _run_git(root, "rev-parse", "--short", "HEAD")
    branch = _run_git(root, "rev-parse", "--abbrev-ref", "HEAD")
    date = _run_git(root, "log", "-1", "--date=short", "--pretty=format:%ad")
    porcelain = _run_git(root, "status", "--porcelain")
    if commit is None or branch is None or date is None or porcelain is None:
        return None, []

    git_info: dict[str, Any] = {
        "commit": commit,
        "branch": branch,
        "date": date,
        "dirty": bool(porcelain),
    }

    recent_commits: list[str] = []
    if commit_count > 0:
        log_out = _run_git(
            root,
            "log",
            f"-n{commit_count}",
            "--date=short",
            "--pretty=format:%h %ad %s",
        )
        if log_out:
            recent_commits = [line for line in log_out.splitlines() if line.strip()]
    return git_info, recent_commits


def parse_changelog_sections(text: str) -> list[dict[str, Any]]:
    sections: list[SectionData] = []
    current_section: SectionData | None = None
    current_sub: dict[str, Any] | None = None
    current_entry_lines: list[str] | None = None

    def flush_entry() -> None:
        nonlocal current_entry_lines
        if current_entry_lines is not None and current_sub is not None:
            joined = " ".join(part for part in current_entry_lines if part)
            if joined:
                current_sub["entries"].append(joined)
        current_entry_lines = None

    def ensure_subsection(heading: str | None) -> dict[str, Any]:
        nonlocal current_sub
        assert current_section is not None
        if current_sub is not None and current_sub["heading"] == heading:
            return current_sub
        sub = {"heading": heading, "entries": []}
        current_section.subsections.append(sub)
        current_sub = sub
        return sub

    for raw_line in text.splitlines():
        section_match = SECTION_RE.match(raw_line)
        if section_match:
            flush_entry()
            current_section = SectionData(
                heading=section_match.group(1).strip(),
                subsections=[],
                intro_lines=[],
            )
            sections.append(current_section)
            current_sub = None
            continue

        if current_section is None:
            continue

        sub_match = SUBSECTION_RE.match(raw_line)
        if sub_match:
            flush_entry()
            ensure_subsection(sub_match.group(1).strip())
            continue

        bullet_match = BULLET_RE.match(raw_line)
        if bullet_match:
            flush_entry()
            if current_sub is None:
                ensure_subsection(None)
            current_entry_lines = [bullet_match.group(1).strip()]
            continue

        if current_entry_lines is not None:
            if raw_line.startswith(("  ", "\t")) and raw_line.strip():
                current_entry_lines.append(raw_line.strip())
                continue
            flush_entry()

        stripped = raw_line.strip()
        if stripped and not any(sub["entries"] for sub in current_section.subsections):
            current_section.intro_lines.append(stripped)

    flush_entry()

    result: list[dict[str, Any]] = []
    for sec in sections:
        non_empty_subs = [sub for sub in sec.subsections if sub["entries"]]
        if not non_empty_subs and sec.intro_lines:
            non_empty_subs = [{"heading": None, "entries": [" ".join(sec.intro_lines)]}]
        if non_empty_subs:
            result.append({"heading": sec.heading, "subsections": non_empty_subs})
    return result


def load_changelog(
    root: Path,
    max_sections: int,
    limit: int | None,
) -> dict[str, Any]:
    changelog_path = root / "CHANGELOG.md"
    if not changelog_path.is_file():
        return {
            "path": str(changelog_path),
            "available": False,
            "sections": [],
            "total_entries": 0,
            "shown_entries": 0,
            "truncated": False,
        }

    try:
        text = changelog_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {
            "path": str(changelog_path),
            "available": False,
            "sections": [],
            "total_entries": 0,
            "shown_entries": 0,
            "truncated": False,
        }

    parsed = parse_changelog_sections(text)[:max_sections]
    total_entries = sum(
        len(sub["entries"]) for sec in parsed for sub in sec["subsections"]
    )

    if limit is None:
        shown_sections = parsed
        shown_entries = total_entries
    else:
        remaining = limit
        shown_entries = 0
        shown_sections = []
        for sec in parsed:
            if remaining <= 0:
                break
            kept_subs = []
            for sub in sec["subsections"]:
                if remaining <= 0:
                    break
                take = sub["entries"][:remaining]
                if take:
                    kept_subs.append({"heading": sub["heading"], "entries": take})
                    shown_entries += len(take)
                    remaining -= len(take)
            if kept_subs:
                shown_sections.append({"heading": sec["heading"], "subsections": kept_subs})

    return {
        "path": str(changelog_path),
        "available": True,
        "sections": shown_sections,
        "total_entries": total_entries,
        "shown_entries": shown_entries,
        "truncated": shown_entries < total_entries,
    }


def collect_bundle_info(
    root: Path,
    *,
    sections: int = 1,
    limit: int | None = 10,
    commits: int = 5,
) -> dict[str, Any]:
    resolved_root = root.resolve()
    name, version, manifest_parity = read_manifest_info(resolved_root)
    git_info, recent_commits = read_git_info(resolved_root, commits)
    changelog = load_changelog(resolved_root, sections, limit)
    return {
        "name": name,
        "version": version,
        "root": str(resolved_root),
        "manifest_parity": manifest_parity,
        "git": git_info,
        "changelog": changelog,
        "recent_commits": recent_commits,
    }


def format_version_lines(info: dict[str, Any]) -> list[str]:
    lines = [
        f"{info['name']} {info['version']}",
        f"root: {info['root']}",
    ]
    git_info = info["git"]
    if git_info is None:
        lines.append("git: unavailable")
    else:
        state = "dirty" if git_info["dirty"] else "clean"
        lines.append(
            f"git: {git_info['commit']} ({git_info['branch']}, {git_info['date']}, {state})"
        )
    parity = info["manifest_parity"]
    if not parity["ok"]:
        details = ", ".join(f"{k}={v}" for k, v in parity["versions"].items()) or "none"
        lines.append(f"warning: manifest version mismatch ({details})")
    return lines


def format_changelog_lines(info: dict[str, Any], next_limit_hint: int) -> list[str]:
    changelog = info["changelog"]
    lines: list[str] = []
    if not changelog["available"]:
        lines.append(f"changelog: unavailable ({changelog['path']})")
    elif not changelog["sections"]:
        lines.append("changelog: no entries found")
    else:
        for idx, sec in enumerate(changelog["sections"]):
            if idx > 0:
                lines.append("")
            lines.append(f"## {sec['heading']}")
            for sub in sec["subsections"]:
                if sub["heading"]:
                    lines.append(f"### {sub['heading']}")
                for entry in sub["entries"]:
                    lines.append(f"- {entry}")
        if changelog["truncated"]:
            remaining = changelog["total_entries"] - changelog["shown_entries"]
            lines.append(
                f"... ({remaining} more entries; pass --all or --limit {next_limit_hint} to see more)"
            )

    recent_commits = info["recent_commits"]
    if recent_commits:
        lines.append("")
        lines.append("Recent commits (git):")
        for item in recent_commits:
            lines.append(f"- {item}")
    return lines


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Display installed z80-skills version, manifest parity, and changelog."
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Show bundle version summary.",
    )
    parser.add_argument(
        "--changelog",
        action="store_true",
        help="Show latest changelog section(s) and recent git commits.",
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        default=10,
        help="Maximum changelog entries to display (default: 10).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Show every entry in the selected changelog section(s).",
    )
    parser.add_argument(
        "--sections",
        type=positive_int,
        default=1,
        help="Number of non-empty changelog sections to include (default: 1).",
    )
    parser.add_argument(
        "--commits",
        type=non_negative_int,
        default=5,
        help="Number of recent git commit subjects to include; 0 disables (default: 5).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Override bundle root directory (default: canonical repo root).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    root = args.root if args.root is not None else resolve_default_root()
    effective_limit = None if args.all else args.limit
    info = collect_bundle_info(
        root,
        sections=args.sections,
        limit=effective_limit,
        commits=args.commits,
    )

    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    show_version = args.version or not args.changelog
    show_changelog = args.changelog or not args.version

    output_lines: list[str] = []
    if show_version:
        output_lines.extend(format_version_lines(info))
    if show_changelog:
        if output_lines:
            output_lines.append("")
        next_hint = max(args.limit + 10, info["changelog"]["total_entries"])
        output_lines.extend(format_changelog_lines(info, next_hint))

    print("\n".join(output_lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
