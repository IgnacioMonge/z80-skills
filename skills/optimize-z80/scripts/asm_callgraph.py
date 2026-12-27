#!/usr/bin/env python3
"""Extract a conservative ASM call graph from asm/lst files."""
from __future__ import annotations

import argparse
import os
import sys
import json
import re
from pathlib import Path

COMMON_SCRIPTS = Path(__file__).resolve().parents[2] / "shrink-z80" / "scripts"
if str(COMMON_SCRIPTS) not in sys.path:
    sys.path.append(str(COMMON_SCRIPTS))

from scan_common import C_EXTS, EXCLUDE_DIRS  # noqa: E402

LABEL = re.compile(r"^\s*([A-Za-z_.$@?][\w.$@?]*):")
EQU_RE = re.compile(r"^\s*(?:[A-Za-z_.$@?][\w.$@?]*:?)?\s+(?:equ|defc)\b|\s*[A-Za-z_.$@?][\w.$@?]*\s*=\s*", re.I)
LISTING_PREFIX_RE = re.compile(
    r"^\s*(?:\d+\s+)?(?:[0-9]{4}|[0-9A-Fa-f]{4}\+?)\s+(?:[0-9A-Fa-f]{2}(?=\s|~|$)(?:\s+[0-9A-Fa-f]{2}(?=\s|~|$))*~?\s*|\s{2,})"
)
STRING_LIT_RE = re.compile(r'"[^"]*"|\'[^\']*\'')
CALL = re.compile(
    r"\b(call|jp)\s+(?:(?:z|nz|c|nc|m|p|pe|po)\s*,\s*)?"
    r"([A-Za-z_.$@?][\w.$@?]*)",
    re.I,
)
EXTS = {".asm", ".s", ".inc", ".lst", ".lis"}
IGNORE_DIRS = EXCLUDE_DIRS | {".mex", "build", "dist", "obj", "out", "gen", "generated"}


def is_ignored(p: Path, root: Path, ignore_dirs: set[str]) -> bool:
    try:
        parts = p.relative_to(root).parts
    except ValueError:
        parts = p.parts
    return any(part in ignore_dirs for part in parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--limit", type=int, default=500, help="maximum edges to emit; 0 means unlimited")
    ap.add_argument("--exclude-dir", action="append", default=[], help="extra directory name to skip")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    if not root.exists():
        raise SystemExit(f"root not found: {root}")
    if root.is_file() and root.suffix.lower() in C_EXTS:
        raise SystemExit(f"C source is not supported, use its ASM or listing: {root}")
    ignore_dirs = IGNORE_DIRS | set(args.exclude_dir or [])
    emit_limit = None if args.limit <= 0 else args.limit
    edges = []
    base = root.parent if root.is_file() else root
    paths = [root] if root.is_file() else [
        p for p in root.rglob("*")
        if p.suffix.lower() in EXTS and not is_ignored(p, root, ignore_dirs) and p.is_file()
    ]
    for p in paths:
        current = None
        is_listing = p.suffix.lower() in {".lst", ".lis"}
        for n, raw in enumerate(p.read_text(errors="replace").splitlines(), 1):
            code = raw.split(";", 1)[0]
            if is_listing:
                code = LISTING_PREFIX_RE.sub("", code, count=1)
            if not code.strip() or EQU_RE.match(code):
                continue
            m = LABEL.match(code)
            if m and not m.group(1).startswith("."):
                current = m.group(1)
            no_strings = STRING_LIT_RE.sub('""', code)
            m = CALL.search(no_strings)
            if m and current:
                edges.append({"file": p.relative_to(base).as_posix(), "line": n, "from": current, "op": m.group(1).lower(), "to": m.group(2)})
    if args.json:
        shown = edges if emit_limit is None else edges[:emit_limit]
        print(json.dumps({"edge_count": len(edges), "truncated": emit_limit is not None and len(edges) > emit_limit, "edges": shown}, indent=2))
        return
    shown = edges if emit_limit is None else edges[:emit_limit]
    for e in shown:
        print(f"{e['file']}:{e['line']} {e['from']} --{e['op']}--> {e['to']}")
    if emit_limit is not None and len(edges) > emit_limit:
        print(f"TRUNCATED {len(edges)-emit_limit} edges")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
