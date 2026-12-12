#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

COMMON_SCRIPTS = Path(__file__).resolve().parents[2] / "shrink-z80" / "scripts"
if str(COMMON_SCRIPTS) not in sys.path:
    sys.path.append(str(COMMON_SCRIPTS))

from scan_common import (  # noqa: E402
    ASM_EXTS,
    C_EXTS,
    EXCLUDE_DIRS,
    LISTING_EXTS,
    TEXT_EXTS,
    collect_pattern_hits,
    read_text_lines,
    rel_path,
    resolve_scope,
)

PREFERRED_DIRS = ("src", "asm", "include", "overlay")
ARTIFACT_DIRS = ("build", "out", "obj", "gen", "generated", "dist")
CODE_EXTS = ASM_EXTS | C_EXTS | LISTING_EXTS

PATTERNS = {
    "toolchain": [
        r"\bzcc\b",
        r"\bzsdcc\b",
        r"\bsdcc\b",
        r"\bsccz80\b",
        r"\bz80asm\b",
        r"\bz80n\b",
        r"-compiler=(?:sdcc|sccz80)",
        r"-clib=[A-Za-z0-9_]+",
        r"-SO\d+",
        r"-startup=\d+",
        r"CRT_STACK_SIZE",
        r"--sdcccall[=\s]*\d+",
        r"--reserve-regs-iy",
        r"--fno-omit-frame-pointer",
        r"--fomit-frame-pointer",
        r"--opt-code-size",
        r"--max-allocs-per-node",
        r"--peep-asm",
        r"--list\b",
        r"-zorg=(?:0x|\$)?[0-9A-Fa-f]+",
        r"custom-copt-rules",
    ],
    "calling_conventions": [
        r"__z88dk_callee",
        r"__z88dk_fastcall",
        r"__naked",
        r"__smallc",
        r"__sdcccall\s*\(\s*[01]\s*\)",
    ],
    "interrupts": [
        r"\bim\s+1\b",
        r"\bim\s+2\b",
        r"\bdi\b",
        r"\bei\b",
    ],
    "fixed_address_clues": [
        r"(?:\$|0x)4000\b|\b16384\b",
        r"(?:\$|0x)5800\b|\b22528\b",
        r"(?:\$|0x)5B[0-9A-Fa-f]{2}\b|\b23296\b",
        r"(?:\$|0x)5C[0-9A-Fa-f]{2}\b|\b23552\b",
        r"(?:\$|0x)FF58\b|\b65368\b",
        r"\boverlay_slot\b",
        r"\bring_buffer\b",
        r"\bprinter buffer\b",
    ],
    "inline_asm": [
        r"__asm\b",
        r"__endasm\b",
        r"#asm\b",
        r"#endasm\b",
    ],
    "firmware_esxdos_divmmc": [
        r"\brst\s+(?:8|\$08|0x08|08h)\b",
        r"\besxdos\b",
        r"\bdivMMC\b",
        r"\bdot command\b",
        r"\bm_getsetdrv\b",
        r"\bf_open\b",
        r"\bf_read\b",
        r"\bf_write\b",
        r"\bf_close\b",
    ],
    "overlays_banks": [
        r"\boverlay\b",
        r"\bbank(ed|ing)?\b",
        r"\bpaged\b",
        r"\bslot\b",
    ],
    "contention_timing": [
        r"\$40[0-9A-Fa-f]{2}",
        r"\$5[0-7][0-9A-Fa-f]{2}",
        r"\b0x40[0-9A-Fa-f]{2}",
        r"\b0x5[0-7][0-9A-Fa-f]{2}",
        r"\bport\s+\$?fe\b",
        r"\bFRAMES\b",
        r"\bfast\b",
        r"\buart\b",
        r"\baudio\b",
        r"\bbeep\b",
    ],
}


def recognized_dirs(root: Path) -> list[Path]:
    return [root / name for name in (*PREFERRED_DIRS, *ARTIFACT_DIRS) if (root / name).exists()]


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    scope = resolve_scope(root, TEXT_EXTS)
    files = scope.files
    recognized = recognized_dirs(root) if root.is_dir() else []
    print(f"root: {root}")
    print(f"dirs_scanned: {rel_path(root, scope.base)}")
    print("recognized_dirs: " + (", ".join(rel_path(p, scope.base) for p in recognized) if recognized else "none"))
    print("dirs_skipped: " + ", ".join(sorted(EXCLUDE_DIRS)))
    print(f"text_files_scanned: {len(files)}")
    for suffix in (".map", ".lst", ".sym", ".opt", ".rul"):
        matches = sorted(path for path in files if path.suffix.lower() == suffix)
        print(f"{suffix} files: {len(matches)}")
        for path in matches[:5]:
            print(f"  - {rel_path(path, scope.base)}")

    pending = {key: re.compile("|".join(patterns), re.I) for key, patterns in PATTERNS.items()}
    sections = {key: [] for key in PATTERNS}
    for path in files:
        if not pending:
            break
        lines, skipped = read_text_lines(path)
        if skipped:
            continue
        for key in list(pending):
            if key in {"interrupts", "inline_asm"} and path.suffix.lower() not in CODE_EXTS:
                continue
            limit = 24 if key == "toolchain" else 8
            collect_pattern_hits(path, scope.base, lines, pending[key], sections[key], limit)
            if len(sections[key]) >= limit:
                del pending[key]

    for section, hits in sections.items():
        print(f"\n[{section}]")
        if not hits:
            print("  none")
            continue
        for hit in hits:
            print(f"  {hit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
