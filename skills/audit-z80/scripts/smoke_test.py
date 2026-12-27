#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(script: str, target: Path, *args: str) -> str:
    proc = subprocess.run([PY, str(ROOT / "scripts" / script), *args, str(target)], text=True, capture_output=True, check=True)
    return proc.stdout.replace("\\", "/")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / ".worktrees" / "app"
        root.mkdir(parents=True)
        for name in ("src", "asm", "build", "lib", "vendor", "tools"):
            (root / name).mkdir()
        (root / "src" / "api.h").write_text("#define FAST __z88dk_fastcall\ntypedef unsigned char u8;\n__smallc int foo(uint8_t a);\nint bar(uint8_t a) __sdcccall(0);\nFAST void baz(uint8_t a);\nu8 typed(u8 a);\nvoid reg_cb(void (*cb)(void));\n", encoding="utf-8")
        (root / "src" / "dummy.c").write_text("int dummy(void) { return 0; }\n", encoding="utf-8")
        (root / "tools" / "host_tool.c").write_text("char hbuf[2]; void h(int i) { hbuf[i] = 1; }\n__z88dk_fastcall int host_fn(int x);\n", encoding="utf-8")
        (root / "main.c").write_text("static const char *names[] = {\"a\", \"b\"};\nchar buf[4];\nvoid safe_const(void) { buf[0] = 'a'; }\nvoid f(int i) { for (int k = 0; k < strlen(\"ab\"); k++) buf[i] = 'x'; }\nint cmp_only(int i) { return buf[i] == 'x'; }\nvoid g(void) { __asm call helper __endasm; }\nvoid caller(void) { x = foo(1); orphan(1); }\n", encoding="utf-8")
        (root / "top.asm").write_text("PUBLIC _plain\n_plain:\n    di\n.local:\n    ret\ncond:\n    push hl\n    jp nz, later\n    pop hl\nlater:\n    ret\ninternal:\n    push hl\n    jr .restore\n.restore:\n    pop hl\n    ret\nrepeat:\n    call nz, helper\n    call nz, helper\n    call nz, helper\n    ret\nwrapper:\n    call helper\n    ret nz\nstale16:\n    dec hl\n    jr nz, stale16\nhijack:\n    ld sp, hl\n    ret\n", encoding="utf-8")
        (root / "asm" / "mod.asm").write_text("PUBLIC _foo, _bar, _orphan\nPUBLIC _typed\n_foo: push hl\n    ret\n_bar:\n    ret\n_orphan:\n    ret\n_typed:\n    ret\n", encoding="utf-8")
        (root / "lib" / "hidden.asm").write_text("hidden:\n    di\n    ret\n", encoding="utf-8")
        (root / "asm" / "returns.asm").write_text(
            "entry:\n    push bc\n    ld a,(hl)\n    or a\n    ret z\n    pop bc\n    ret\n"
            "stream:\n    ld bc,0\n    otir\n    ret\n"
            "copy:\n    ld bc,0\n    ldir\n    ret\n"
            "late:\n    dec hl\n    jr nz,late\n    ret\n",
            encoding="utf-8",
        )
        (root / "build" / "gen.lst").write_text("    rst 8\n", encoding="utf-8")
        (root / "build" / "app.map").write_text("__BSS_END_tail = $9000 ;\n__register_sp = $FF00 ;\n", encoding="utf-8")
        (root / "vendor" / "bad.map").write_text("bad = $0000 ;\n", encoding="utf-8")
        sym_path = root / "build" / "app.sym"
        sym_path.write_text("16384 drawFast\n__BSS_END_tail EQU 36864\n__register_sp: EQU 0x0000FF00\n", encoding="utf-8")
        amb_sym = root / "build" / "amb.sym"
        amb_sym.write_text("4000 drawFast\n9000 __BSS_END_tail\n9999 __register_sp\n", encoding="utf-8")

        z80 = run("z80_pattern_scan.py", root)
        assert "main.c" in z80 and "top.asm" in z80 and "lib/hidden.asm" in z80
        assert "tools/host_tool.c" not in z80 and "host_only_files_skipped: tools/=1\n" in z80
        linked = Path(tmp) / "linked"
        (linked / "src").mkdir(parents=True)
        (linked / "tools").mkdir()
        (linked / "tools" / "host.c").write_text("int host;\n", encoding="utf-8")
        try:
            (linked / "src" / "host.c").symlink_to(linked / "tools" / "host.c")
        except OSError:
            pass  # Windows may need a privilege to create links
        else:
            assert "host_only_files_skipped: tools/=2\n" in run("z80_pattern_scan.py", linked)
        assert "mixed-pointer-literal-table" in z80
        assert "small-buffer-write" in z80
        sbw_section = z80.split("[small-buffer-write]", 1)[1].split("\n\n", 1)[0]
        assert "buf[i] = 'x'" in sbw_section and "buf[0] = 'a'" not in sbw_section
        assert "cmp_only" not in sbw_section
        assert "strlen-or-libcall-in-loop" in z80
        assert "stale-flag-branch" in z80 and "jr nz, stale16" in z80.split("[stale-flag-branch]", 1)[1].split("\n\n", 1)[0]
        assert "returns.asm:18: jr nz,late\n  note: conditional branch follows flag-neutral instruction at line 17;" in z80
        assert "sp-hijack-at-exit" in z80 and "top.asm:" in z80.split("[sp-hijack-at-exit]", 1)[1].split("\n\n", 1)[0]
        assert "inline-asm-register-clobber" in z80
        assert "exit-with-interrupts-disabled" in z80
        stack_section = z80.split("[stack-delta-at-exit]", 1)[1].split("\n\n", 1)[0] if "[stack-delta-at-exit]" in z80 else ""
        assert "top.asm" not in stack_section
        assert (
            "returns.asm:5" in stack_section and "returns.asm:7" not in stack_section
        ), stack_section
        block_section = z80.split("[block-op-bc-zero]", 1)[1].split("\n\n", 1)[0]
        assert "256" in block_section and "65536" in block_section, block_section
        assert "helper:" in z80 and "nz:" not in z80
        tail_section = z80.split("[call-followed-by-ret]", 1)[1].split("\n\n", 1)[0] if "[call-followed-by-ret]" in z80 else ""
        assert "wrapper" not in tail_section
        assert "build/gen.lst" in z80
        high = run("z80_pattern_scan.py", root, "--level", "high")
        assert "level: high" in high
        assert "exit-with-interrupts-disabled" in high
        assert "repeated-call-targets] count=0" in high

        abi = run("abi_inventory.py", root)
        assert "__smallc" in abi
        assert "host_fn" not in abi and "build/gen.lst" not in abi
        assert "__sdcccall(0)" in abi
        assert "FAST->__z88dk_fastcall" in abi
        assert "_foo <- asm/mod.asm" in abi and "_bar <- asm/mod.asm" in abi
        assert "foo: src/api.h" in abi and "foo: main.c" not in abi
        assert "_orphan <- asm/mod.asm" in abi and "orphan:" not in abi
        assert "typed:" in abi and "return=unknown/typedef-like" in abi
        assert "void:" not in abi
        assert "[asm_c_boundary_pairs]" in abi
        big = root / "big.asm"
        big.write_bytes(b" " * 2_000_001)
        assert "files_skipped_too_large: 1\n" in run("abi_inventory.py", big)
        cmd = [PY, str(ROOT / "scripts" / "preflight_scan.py"), str(big)]
        assert "big.asm: over 2000000 bytes" in subprocess.run(cmd, text=True, capture_output=True, check=True).stderr
        big.unlink()

        preflight = run("preflight_scan.py", root)
        assert "main.c" in preflight and "top.asm" in preflight and "lib/hidden.asm" in preflight
        assert "build/gen.lst" in preflight
        assert "rst 8" in preflight.lower()

        summary = run("map_summary.py", sym_path)
        assert "symbol_file:" in summary
        assert "sym-addr-name=1" in summary and "sym-equ=2" in summary
        assert "address_base: decimal=2, hex=1" in summary
        assert "drawFast: $4000" in summary
        assert "stack_gap: 28416 bytes ($FF00 - $9000)" in summary
        assert "note: approximate" in summary

        root_summary = run("map_summary.py", root)
        assert "vendor/bad.map" not in root_summary
        assert "build/app.map" in root_summary
        assert "selected_reason: only .map outside skipped dirs" in root_summary

        zero_map = root / "zero.map"
        zero_map.write_text("__BSS_END_tail = $0000 ;\n__register_sp = $0000 ;\n", encoding="utf-8")
        zero = run("map_summary.py", zero_map)
        assert "stack_gap: 0 bytes ($0000 - $0000)" in zero

        stack_maps = root / "stack_maps"
        stack_maps.mkdir()
        shrink_summary = ROOT.parent / "shrink-z80" / "scripts" / "map_summary.py"
        for name, stack, expected, row_gap in (
            ("wrap", "$0000", "28672 bytes ($10000 - $9000; 64K wraparound from $0000)", "28672"),
            ("basic", "$FFFF", "unverified (BASIC SP sentinel $FFFF)", "n/a"),
        ):
            stack_map = stack_maps / f"{name}.map"
            stack_map.write_text(
                f"TAR__register_sp = {stack} ;\n__register_sp = $FF00 ;\n"
                "__BSS_END_tail = $9000 ;\n__BSS_tail = $8000 ;\n",
                encoding="utf-8",
            )
            audit = run("map_summary.py", stack_map)
            shrink = subprocess.run([PY, str(shrink_summary), str(stack_map)],
                                    text=True, capture_output=True, check=True).stdout
            assert f"stack_gap: {expected}" in audit, audit
            assert f"stack_gap: {expected}" in shrink, shrink
            assert f"  stack_gap: {row_gap}\n" in shrink, shrink
            assert "stack_gap: -36864" not in audit and "stack_gap: 28671" not in audit
        matrix = subprocess.run([PY, str(shrink_summary), str(stack_maps), "--all"],
                                text=True, capture_output=True, check=True).stdout
        assert "  wrap | None | unknown | 28672 |" in matrix, matrix
        assert "  basic | None | unknown | None |" in matrix, matrix

        dup_map = root / "duplicate.map"
        dup_map.write_text("same = $1000 ;\nsame = $2000 ;\n", encoding="utf-8")
        duplicate = run("map_summary.py", dup_map)
        assert "warning: conflicting duplicate symbol same: $1000, $2000" in duplicate

        amb = run("map_summary.py", amb_sym)
        assert "ambiguous-plain-numeric=3" in amb
        assert "warning: plain 4-digit .sym addresses are ambiguous" in amb
        assert "stack_gap: unverified" in amb
        forced = run("map_summary.py", amb_sym, "--sym-base", "hex")
        assert "drawFast: $4000" in forced
        assert "stack_gap: 2457 bytes ($9999 - $9000)" in forced

        amb_sym.write_text("__BSS_END_tail = 9000 ;\n__register_sp = 9999 ;\n", encoding="ascii")
        assert "stack_gap: unverified" in run("map_summary.py", amb_sym)
        assert "stack_gap: 999 bytes" in run("map_summary.py", amb_sym, "--sym-base", "decimal")
        assert "stack_gap: 2457 bytes" in run("map_summary.py", amb_sym, "--sym-base", "hex")
        numeric_map = root / "numeric.map"
        numeric_map.write_bytes(amb_sym.read_bytes())
        assert "stack_gap: 2457 bytes" in run("map_summary.py", numeric_map)

    print("smoke ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
