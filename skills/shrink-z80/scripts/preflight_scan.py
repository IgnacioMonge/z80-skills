#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

from scan_common import (
    BINARY_ARTIFACT_EXTS,
    BUILD_EXTS,
    TEXT_EXTS,
    active_source_lines,
    collect_pattern_hits,
    print_scope,
    read_text_lines,
    rel_path,
    resolve_scope,
)

ZX0_OR_TRAMAZX = r"\b(?:dzx0\w*|tramazx(?:_compact|_end|_short)?)\b|\.tzc\b"

PATTERNS = {
    "build_flags": [
        r"\bzcc\b", r"\bzsdcc\b", r"\bsdcc\b", r"\bsccz80\b", r"-compiler=sdcc", r"-compiler=sccz80",
        r"-clib=[A-Za-z0-9_]+", r"-startup=\d+", r"--sdcccall[=\s]*\d+", r"--reserve-regs-iy",
        r"--max-allocs-per-node", r"--peep-asm", r"--list\b", r"--fomit-frame-pointer",
        r"--opt-code-size", r"-SO\d", r"-zorg=(?:0x|\$)?[0-9A-Fa-f]+", r"custom-copt-rules",
        r"__preserves_regs\b", r"(?:callee_saves|--callee-saves)\b", r"--lospre-unsafe-read\b",
        r"--peep-return\b", r"\bCLIB_OPT_PRINTF\b", r"\bCLIB_MALLOC_HEAP_SIZE\b",
        r"\bCLIB_STDIO_HEAP_SIZE\b", r"\bCLIB_EXIT_STACK_SIZE\b", r"\bCRT_ENABLE_RESTART\b",
        r"\bzpragma\.inc\b", r"(?<![\w+])\+zxn\b", r"\bz80n\b", r"\b_BitInt\s*\(",
    ],
    "artifacts_and_rules": [
        r"\.map\b", r"\.lst\b", r"\.lis\b", r"\.sym\b", r"\.opt\b", r"\.rul\b",
        r"\.rel\b", r"\.ihx\b", r"\.lk\b", r"\.noi\b", r"\.mem\b",
        r"CRT_STACK_SIZE", r"z88dk-zx0", r"z88dk-zx7", r"\bzx0\b", r"\bzx7\b", ZX0_OR_TRAMAZX,
        r"\blzsa\b", r"\brle\b", r"\bupkr\b", r"\bsalvador\b", r"\bzx2\b",
        r"\bzx5\b", r"\bapultra\b", r"\blz48\b", r"\blz49\b", r"\bexomizer\b",
        r"\bnextreg\b",
    ],
}
ARTIFACT_EXTS = {".map", ".lst", ".lis", ".sym", ".opt", ".rul", ".rel", ".ihx", ".lk", ".noi", ".mem"}


def scan_preflight(files: list[Path], base: Path) -> tuple[dict[str, list[str]], list[tuple[str, str]]]:
    compiled = {key: re.compile("|".join(patterns), re.I) for key, patterns in PATTERNS.items()}
    sections = {key: [] for key in PATTERNS}
    has_z88dk = False
    has_crt_pragmas = False
    has_sdcc = False
    has_z80n = False
    has_compression = False
    has_bitint = False

    for path in files:
        if path.suffix.lower() in BINARY_ARTIFACT_EXTS:
            continue
        lines, skipped = read_text_lines(path)
        if skipped:
            continue
        for key, pattern in compiled.items():
            collect_pattern_hits(path, base, lines, pattern, sections[key], 20)
        text = "\n".join(line for _, line in active_source_lines(path, lines))
        if not text:
            continue
        if re.search(r"\bzcc\b|\bz88dk\b|(?<![\w+])\+zxn?\b", text, re.IGNORECASE):
            has_z88dk = True
        if re.search(
            r"\b(?:CLIB_OPT_PRINTF|CLIB_MALLOC_HEAP_SIZE|CLIB_STDIO_HEAP_SIZE|CLIB_EXIT_STACK_SIZE|CRT_ENABLE_RESTART)\b|\bzpragma\.inc\b",
            text,
            re.IGNORECASE,
        ):
            has_crt_pragmas = True
        if re.search(r"\b(?:sdcc|zsdcc)\b|-compiler=sdcc", text, re.IGNORECASE):
            has_sdcc = True
        if re.search(r"(?<![\w+])\+zxn\b|\bz80n\b|\bnextreg\b", text, re.IGNORECASE):
            has_z80n = True
        if re.search(
            ZX0_OR_TRAMAZX + r"|\b(?:z88dk-zx[07]|zx0|zx7|zx2|zx5|upkr|salvador|lzsa[12]?|apultra|lz48|lz49|exomizer|rle)\b",
            text,
            re.IGNORECASE,
        ):
            has_compression = True
        if re.search(r"\b_BitInt\s*\(", text):
            has_bitint = True

    triggers: list[tuple[str, str]] = []
    if has_z88dk and not has_crt_pragmas:
        triggers.append((
            "z88dk_crt_pragmas",
            "check CRT/clib pruning pragmas (CLIB_OPT_PRINTF, CLIB_MALLOC_HEAP_SIZE, CLIB_STDIO_HEAP_SIZE, CLIB_EXIT_STACK_SIZE, CRT_ENABLE_RESTART) in c-patterns.md",
        ))
    if has_sdcc:
        triggers.append((
            "sdcc_abi_levers",
            "check __preserves_regs, --callee-saves, and static locals vs IX frames in c-patterns.md",
        ))
    if has_z80n:
        triggers.append((
            "z80n_next_surface",
            "Next/Z80N target detected; load ../../optimize-z80/references/z80n-next.md",
        ))
    if has_compression:
        triggers.append((
            "compression_pipeline",
            "codec/packed asset signal; check size-playbook-extended.md#f-compression-and-asset-pipelines-net-accounting",
        ))
    if has_bitint:
        triggers.append((
            "bitint_trap",
            "check _BitInt(N) non-native width runtime bloat trap in c-patterns.md",
        ))
    return sections, triggers


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    scope = resolve_scope(target, TEXT_EXTS | BUILD_EXTS)
    print_scope(scope)

    for suffix in sorted(ARTIFACT_EXTS):
        matches = [path for path in scope.files if path.suffix.lower() == suffix]
        print(f"{suffix} files: {len(matches)}")
        for path in matches[:8]:
            print(f"  - {rel_path(path, scope.base)}")

    binary = [path for path in scope.files if path.suffix.lower() in BINARY_ARTIFACT_EXTS]
    print("\n[binary_artifacts]")
    if not binary:
        print("  none")
    else:
        for path in sorted(binary):
            stat = path.stat()
            print(f"  {rel_path(path, scope.base)} size={stat.st_size} mtime={int(stat.st_mtime)}")

    maps = [path for path in scope.files if path.suffix.lower() == ".map"]
    if len(maps) > 1:
        print("\n[map_candidates]")
        for path in sorted(maps):
            stat = path.stat()
            print(f"  {rel_path(path, scope.base)} size={stat.st_size} mtime={int(stat.st_mtime)}")
        print("  note: multiple maps found; main agent must choose one explicitly before byte claims")

    sections, triggers = scan_preflight(scope.files, scope.base)
    for section, hits in sections.items():
        print(f"\n[{section}]")
        if not hits:
            print("  none")
            continue
        for hit in hits:
            print(f"  {hit}")

    print("\n[auto_triggers]")
    if not triggers:
        print("  none")
    else:
        for name, guidance in triggers:
            print(f"  {name}: {guidance}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
