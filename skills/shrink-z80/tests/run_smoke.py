#!/usr/bin/env python3
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import os
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(*args: str, expect: int = 0) -> str:
    proc = subprocess.run([PY, *args], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if proc.returncode != expect:
        raise AssertionError(f"expected exit {expect}, got {proc.returncode}: {' '.join(args)}\n{proc.stdout}")
    return proc.stdout


def section(out: str, name: str) -> list[str]:
    chunk = out.split(f"[{name}]", 1)[-1].split("note:", 1)[0]
    return [line.strip() for line in chunk.splitlines()]


def main() -> int:
    print(run(str(SKILL / "tests" / "test_technique_examples.py")), end="")
    print(run(str(SKILL / "tests" / "test_artifact_freshness.py")), end="")
    skill_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    dispatcher_text = (SKILL / "references" / "dispatcher.md").read_text(encoding="utf-8")
    agent_text = (SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8")
    orchestration_text = (SKILL / "references" / "agent-orchestration.md").read_text(encoding="utf-8")
    assert "../workflow/SKILL.md" in skill_text
    assert "## Workflow Boundary" in orchestration_text
    assert "C:/Program Files" not in skill_text + dispatcher_text
    assert "`agent`" in skill_text and "`agent`" in dispatcher_text
    assert "tools/shrink-agent/shrink_agent.py" in skill_text

    byte_text = (SKILL / "references" / "z80-byte-evidence.md").read_text(encoding="utf-8")
    blackbook_text = (SKILL / "references" / "size-blackbook.md").read_text(encoding="utf-8")
    assert "`reti`/`retn` = 2" in byte_text
    assert "ASCII-hex without table or branch (6 bytes)" in blackbook_text

    research = (SKILL / "references" / "external-research.md").read_text(encoding="utf-8")
    method = "../../audit-z80/references/research-method.md"
    assert f"]({method})" in research and "Research when" in research
    shared_research = (SKILL / "references" / method).read_text(encoding="utf-8")
    assert "Diversify sources:" in shared_research and "## Budget and stop" in shared_research

    for relative in (
        "references/hard-contract.md",
        "references/agent-orchestration.md",
        "references/reporting.md",
    ):
        assert "multi-target" in (SKILL / relative).read_text(encoding="utf-8").lower()

    root = Path(tempfile.mkdtemp(prefix="shrink-z80-smoke-"))
    try:
        (root / "src").mkdir()
        (root / "engine").mkdir()
        (root / "build").mkdir()
        (root / "single.asm").write_text("start:\n  jr nz,skip\n  ret z\n  call live\nskip:\n  ret\nlive:\n  ret\n", encoding="ascii")
        (root / "main.c").write_text("static int unused(void){ return 1; }\nint used(void){ return 2; }\nint main(void){ return used(); }\n", encoding="ascii")
        (root / "src" / "a.c").write_text("void a(void){ printf(\"SRC\"); }\n", encoding="ascii")
        (root / "src" / "arith.c").write_text("char *p;\nint deref(void){return *p;}\nint mul3(int x){return x * 3;}\n", encoding="ascii")
        (root / "engine" / "hidden.c").write_text("void hidden(void){ printf(\"ENGINE\"); }\n", encoding="ascii")
        (root / "tools").mkdir()
        (root / "tools" / "host.c").write_text("void host(void){ printf(\"HOST_ONLY\"); printf(\"HOST_ONLY\"); }\n", encoding="ascii")
        (root / "Makefile").write_text('noise := malloc("MAKE_NOISE")\n', encoding="ascii")
        (root / "build" / "gen.asm").write_text("call z,__mulint\nld ix,$8000\nret\n", encoding="ascii")
        (root / "build" / "a.map").write_text("__CODE_head = $8000 ;\n__CODE_size = $000C ;\n__CODE_tail = $800C ;\n__CODE_END_tail = $8080 ;\n__mulint = $8010 ;\n", encoding="ascii")
        (root / "src" / "data.asm").write_text("table: db " + ",".join(["0"] * 50 + [str(i) for i in range(50)]) + "\n", encoding="ascii")
        (root / "src" / "strings.asm").write_text('db "ASM_DUP"\ndb "ASM_DUP"\n', encoding="ascii")
        (root / "src" / "comments.c").write_text(
            "// \"COMMENT_DUP\"\n/* \"COMMENT_DUP\" */\n#if 0\nconst char *x = \"COMMENT_DUP\";\n#endif\nconst char *ok = \"ACTIVE_ONE\";\n",
            encoding="ascii",
        )
        (root / "noise.asm").write_text("push hl\nld (hl),a\nld h,$40\nret\n", encoding="ascii")
        (root / "conditional_tail.asm").write_text("wrap:\n  call nz,foo\n  ret\nfoo:\n  ret\n", encoding="ascii")
        (root / "fallthrough.asm").write_text("start:\n  call first\n  call second\n  ret\nfirst:\n  ret\nsecond:\n  ret\n", encoding="ascii")
        (root / "dead_comments.asm").write_text("start:\n  ret\nunused:\n  ret\n; call unused\n", encoding="ascii")
        (root / "dead_comments.c").write_text("static void unused(void){}\nint main(void){return 0;}\n// unused();\n#if 0\nunused();\n#endif\n", encoding="ascii")
        nested = root / ".worktrees" / "app"
        (nested / "vendor").mkdir(parents=True)
        (nested / "vendor" / "extra.map").write_text("unused = $0000 ;\n", encoding="ascii")
        (nested / "app.map").write_text("__mulint = $8000 ; addr, public\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(nested))
        assert "__mulint" in out and "extra.map" not in out
        out = run(str(SKILL / "scripts" / "map_summary.py"), str(nested))
        assert "app.map" in out and "extra.map" not in out

        (root / "alias_only").mkdir()
        (root / "alias_only" / "mixed.c").write_text("void foo(void){}\nint main(void){return 0;}\n", encoding="ascii")
        (root / "alias_only" / "mixed.asm").write_text("start:\n  call _foo\n  ret\n", encoding="ascii")
        (root / "inactive_lbp").mkdir()
        (root / "inactive_lbp" / "main.c").write_text("int main(void){return 0;}\n#if 0\nprintf(\"x\");\n#endif\n/* printf(\"comment\"); */\n", encoding="ascii")
        (root / "inactive_lbp" / "a.map").write_text("printf = $8000 ;\n", encoding="ascii")
        (root / "build" / "foo.lst").write_text("call z,__mulint\nret\n", encoding="ascii")
        (root / "build" / "blob.tap").write_bytes(b"\x00\xff" * 32)

        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root / "single.asm"))
        assert "scope_kind: file" in out and "files_scanned: 1" in out

        out = run(str(SKILL / "scripts" / "map_summary.py"), str(root / "build" / "a.map"))
        assert "CODE: head=$8000 tail=$8080 size=128" in out
        assert "[resident_vs_banked_heuristic]" in out
        assert "[crt_startup_drag]" in out

        out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(root), str(root / "build" / "a.map"))
        assert "src" in out and "engine" in out
        assert "HOST_ONLY" not in out and "MAKE_NOISE" not in out
        arith_rows = section(out, "c_arithmetic_candidates")
        assert not any("return *p" in line for line in arith_rows)
        assert any("return x * 3" in line for line in arith_rows)
        out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(root / "tools" / "host.c"))
        assert "HOST_ONLY" in out
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root))
        assert "HOST_ONLY" not in out
        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root))
        assert "host:" not in out
        out = run(str(SKILL / "scripts" / "literal_dup_scan.py"), str(root))
        assert "HOST_ONLY" not in out

        out = run(str(SKILL / "scripts" / "literal_dup_scan.py"), str(root))
        assert "estimated_net_save" not in out and "exact_codec_required" in out
        assert "COMMENT_DUP" not in out
        assert "2x | ASM_DUP" in out and "4x | ASM_DUP" not in out

        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root / "noise.asm"))
        assert "\n[stack-blitter-shape]" not in out
        assert "\n[compiled-sprite-shape]" not in out
        assert "\n[page-local-indexing]" not in out
        assert "[low-signal-aggregate] count=0" in out

        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root / "conditional_tail.asm"))
        assert "\n[tail-call-wrapper]" not in out

        stack_args = root / "stack_args.asm"
        stack_args.write_text("wrap:\n  push de\n  call foo\n  ret\nfoo:\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(stack_args))
        assert "\n[tail-call-wrapper]" not in out
        plain_tail = root / "plain_tail.asm"
        plain_tail.write_text("wrap:\n  call foo\n  ret\nfoo:\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(plain_tail))
        assert "\n[tail-call-wrapper]" in out

        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root / "fallthrough.asm"))
        assert "\n[fallthrough-call-chain]" in out

        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "single.asm"))
        assert "skip:" not in out.split("[possible_unreferenced_symbols]", 1)[-1]

        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "main.c"))
        lines = section(out, "possible_unreferenced_symbols")
        assert any(line.startswith("unused:") for line in lines)
        assert not any(line.startswith("used:") for line in lines)

        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "dead_comments.asm"))
        assert any(line.startswith("unused:") for line in section(out, "possible_unreferenced_symbols"))

        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "dead_comments.c"))
        assert any(line.startswith("unused:") for line in section(out, "possible_unreferenced_symbols"))

        cb_and_djnz = root / "cb_and_djnz"
        cb_and_djnz.mkdir()
        (cb_and_djnz / "loop.asm").write_text(
            "start:\n  ld b,4\nloop_lbl:\n  djnz loop_lbl\n  ld hl,tbl\n  ret\ntbl:\n  defw tbl_target\ntbl_target:\n  ret\ndead_asm:\n  ret\n",
            encoding="ascii",
        )
        (cb_and_djnz / "cb.c").write_text(
            "static void proto_unused(void);\nstatic void proto_unused(void){}\nstatic void my_cb(void){}\nvoid (*const fns[])(void) = { my_cb };\nint main(void){ return fns[0] != 0; }\n",
            encoding="ascii",
        )
        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(cb_and_djnz))
        unref_cb = section(out, "possible_unreferenced_symbols")
        assert not any(line.startswith(("loop_lbl:", "tbl:", "tbl_target:", "my_cb:")) for line in unref_cb), unref_cb
        assert any(line.startswith("dead_asm:") for line in unref_cb), unref_cb
        assert any(line.startswith("proto_unused:") for line in unref_cb), unref_cb

        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "alias_only" / "mixed.c"))
        assert any(line.startswith("foo:") for line in section(out, "possible_unreferenced_symbols"))
        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(root / "alias_only"))
        assert not any(line.startswith("foo:") for line in section(out, "possible_unreferenced_symbols"))

        out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(root / "inactive_lbp"), str(root / "inactive_lbp" / "a.map"))
        assert "printf(" not in out

        const_map = root / "const_helpers.map"
        const_map.write_text(
            "TAR__clib_malloc_heap_size = $FFFFFFFF ; const, local\n"
            "__code_alloc_malloc_size = $0000 ; const, public\n"
            "__mulint = $8010 ; addr, public\n",
            encoding="ascii",
        )
        out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(root), str(const_map))
        assert "TAR__clib_malloc_heap_size" not in out
        assert "__code_alloc_malloc_size" not in out
        assert "__mulint" in out

        out = run(str(SKILL / "scripts" / "generated_helper_scan.py"), str(root), str(root / "build" / "a.map"))
        assert "__mulint" in out

        out = run(str(SKILL / "scripts" / "preflight_scan.py"), str(root))
        assert "[binary_artifacts]" in out and "blob.tap" in out
        # Scanner subprocess latency must not make this fresh fixture stale.
        for path in root.rglob("*"):
            if path.is_file():
                os.utime(path, (1_700_000_000, 1_700_000_000))
        out = run(str(SKILL / "scripts" / "artifact_freshness.py"), str(root))
        assert "verdict: FRESH" in out
        out = run(str(SKILL / "scripts" / "generated_helper_scan.py"), str(root / "build" / "foo.lst"), str(root / "build" / "a.map"))
        assert "[listing]" in out

        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(root / "build" / "gen.asm"))
        assert "[generated_asm]" in out

        # --- audit1: scanner semantics ---
        im2_only = root / "im2_only.asm"
        im2_only.write_text("  im 2\n  ld i,a\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(im2_only))
        assert "[im2-present]" in out
        assert "[im2-rom-hole-candidate]" not in out

        im2_rom = root / "im2_rom.asm"
        im2_rom.write_text("  ld a,$39\n  ld i,a\n  im 2\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(im2_rom))
        assert "[im2-rom-hole-candidate]" in out

        generic_inc = root / "generic_inc.asm"
        generic_inc.write_text("start:\n  inc d\n  inc h\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(generic_inc))
        assert "[next-line-ula]" not in out

        far_ula = root / "far_ula.asm"
        far_ula.write_text("  ld hl,$4000\n" + "  nop\n" * 20 + "  inc d\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(far_ula))
        assert "[next-line-ula]" not in out

        ula_ctx = root / "ula_ctx.asm"
        ula_ctx.write_text(
            "  ld hl,$4000\nupde:\n  inc d\n  ld a,d\n  and 7\n  ret nz\n  ret\n",
            encoding="ascii",
        )
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(ula_ctx))
        assert "[next-line-ula]" in out

        one_dec = root / "one_dec.asm"
        one_dec.write_text("  call dzx0_standard\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(one_dec))
        assert "[decoder-present]" in out
        assert "[multi-decoder-smell]" not in out

        one_dec.write_text("  call tramazx_compact\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "preflight_scan.py"), str(one_dec))
        assert "compression_pipeline:" in out
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(one_dec))
        assert "[decoder-present]" in out and "[multi-decoder-smell]" not in out

        one_dec.write_text('  incbin "sprites.tzc"\n', encoding="ascii")
        assert "compression_pipeline:" in run(str(SKILL / "scripts" / "preflight_scan.py"), str(one_dec))

        two_dec = root / "two_dec"
        two_dec.mkdir()
        (two_dec / "a.asm").write_text("  call dzx0_standard\n  ret\n", encoding="ascii")
        (two_dec / "b.asm").write_text("  call deexo\n  ret\n", encoding="ascii")
        out = run(str(SKILL / "scripts" / "z80_pattern_scan.py"), str(two_dec))
        assert "[multi-decoder-smell]" in out

        # map matrix
        (root / "build" / "b.map").write_text(
            "__CODE_head = $C000 ;\n__CODE_tail = $C100 ;\n__BSS_tail = $C200 ;\n"
            "TAR__register_sp = $FF58 ;\n__BANK_1_head = $C000 ;\n"
            "__BANK_1_tail = $C080 ;\n",
            encoding="ascii",
        )
        out = run(str(SKILL / "scripts" / "map_summary.py"), str(root / "build"), "--all")
        assert "[target_row]" in out
        assert "[multi_map_matrix]" in out
        assert "paged_slot_or_high_ram" in out
        assert "bank_sections: 1" in out
        assert "bank_payload: 128" in out
        assert "BANK_1: head=$C000 tail=$C080 size=128" in out

        # docs: net domains + upde 15
        rep = (SKILL / "references" / "reporting.md").read_text(encoding="utf-8")
        assert "Net_storage" in rep and "Workspace/stack/BSS peak delta" in rep
        assert "Multi-Target Gate" in rep
        assert "Plain-Language Decision Split" in rep

        # auto_triggers in preflight_scan.py
        auto_dir = root / "auto_triggers_proj"
        auto_dir.mkdir()
        (auto_dir / "Makefile").write_text("CC = zcc +zxn -compiler=sdcc\nPACK = salvador\n", encoding="ascii")
        (auto_dir / "app.c").write_text(
            "void leaf(void) __preserves_regs(d, e);\nint main(void) { return 0; }\n",
            encoding="ascii",
        )
        auto_out = run(str(SKILL / "scripts" / "preflight_scan.py"), str(auto_dir))
        trig_block = auto_out.split("[auto_triggers]", 1)[1]
        for expected in ("z88dk_crt_pragmas:", "sdcc_abi_levers:", "z80n_next_surface:", "compression_pipeline:"):
            assert expected in trig_block, trig_block
        (auto_dir / "Makefile").write_text("PACK = TramaZX.exe\n", encoding="ascii")
        assert "compression_pipeline:" in run(str(SKILL / "scripts" / "preflight_scan.py"), str(auto_dir))

        # --- P3: freshness per-unit + net checker ---
        per_unit = root / "per_unit"
        (per_unit / "pkg_a").mkdir(parents=True)
        (per_unit / "pkg_b").mkdir()
        (per_unit / "pkg_a" / "Makefile").write_text("all:\n", encoding="ascii")
        (per_unit / "pkg_b" / "Makefile").write_text("all:\n", encoding="ascii")
        (per_unit / "pkg_a" / "a.c").write_text("int a(void){return 1;}\n", encoding="ascii")
        (per_unit / "pkg_b" / "b.c").write_text("int b(void){return 2;}\n", encoding="ascii")
        (per_unit / "pkg_a" / "a.map").write_text("__CODE_head = $8000 ;\n", encoding="ascii")
        base = time.time() - 100
        os.utime(per_unit / "pkg_a" / "Makefile", (base, base))
        os.utime(per_unit / "pkg_b" / "Makefile", (base, base))
        os.utime(per_unit / "pkg_a" / "a.c", (base, base))
        os.utime(per_unit / "pkg_a" / "a.map", (base + 10, base + 10))
        # Make only pkg_b source newer so global mode would stale pkg_a.
        (per_unit / "pkg_b" / "b.c").write_text("int b(void){return 3;}\n", encoding="ascii")
        os.utime(per_unit / "pkg_b" / "b.c", (base + 20, base + 20))
        out = run(str(SKILL / "scripts" / "artifact_freshness.py"), str(per_unit), "--mode", "per-unit")
        assert "mode: per-unit" in out
        assert "[global_mode_info]" in out
        assert "pkg_a" in out and "FRESH" in out
        out = run(str(SKILL / "scripts" / "artifact_freshness.py"), str(per_unit / "pkg_a"), "--mode", "per-unit")
        assert "verdict: FRESH" in out

        staged = root / "staged"
        staged.mkdir()
        staged_make = staged / "Makefile"
        staged_make.write_text("all:\n", encoding="ascii")
        staged_src = staged / "main.c"
        staged_map = staged / "main.map"
        staged_gen = staged / "generated.h"
        staged_ovl = staged / "overlay.ovl"
        staged_release = staged / "release"
        staged_release.mkdir()
        staged_asset = staged_release / "raw.bin"
        staged_src.write_text("int main(void){return 0;}\n", encoding="ascii")
        staged_map.write_text("__CODE_head = $8000 ;\n", encoding="ascii")
        staged_gen.write_text("/* AUTO-GENERATED -- DO NOT EDIT */\n", encoding="ascii")
        staged_ovl.write_bytes(b"OVL")
        staged_asset.write_bytes(b"ASSET")
        base_time = time.time() - 100
        for path, delta in ((staged_make, 0), (staged_src, 0), (staged_asset, 0), (staged_map, 10), (staged_gen, 20), (staged_ovl, 30)):
            os.utime(path, (base_time + delta, base_time + delta))
        out = run(str(SKILL / "scripts" / "artifact_freshness.py"), str(staged), "--mode", "per-unit", expect=1)
        assert "STAGED generated.h" in out and "verdict: STALE" in out
        assert "STALE main.map" in out and "FRESH overlay.ovl" in out
        out = run(str(SKILL / "scripts" / "artifact_freshness.py"), str(staged), "--mode", "global", expect=1)
        assert "verdict: STALE" in out

        out = run(
            str(SKILL / "scripts" / "net_compression_check.py"),
            "--original",
            "1000",
            "--packed",
            "400",
            "--decoder",
            "69",
            "--assets-sharing-decoder",
            "4",
            "--call-glue",
            "6",
            "--workspace",
            "256",
            "--workspace-mode",
            "reuse",
            "--pressure-target",
            "storage",
        )
        assert "Net_storage" in out
        assert "RAM_peak_delta" in out
        assert "claim_figure: Net_storage" in out
        # Conservative decoder share: ceil(69/4)=18.
        assert "Net_storage = 1000 - (400 + 18 + 6) = 576" in out
        assert "workspace reuse is not proven" in out
        out = run(
            str(SKILL / "scripts" / "net_compression_check.py"),
            "--original",
            "1000",
            "--packed",
            "400",
            "--decoder",
            "69",
            "--workspace",
            "256",
        )
        assert "workspace: 256 mode=exclusive" in out
        assert "RAM_peak_delta = 256 + 0 = 256" in out
        out = run(
            str(SKILL / "scripts" / "net_compression_check.py"),
            "--original",
            "100",
            "--packed",
            "50",
            "--decoder",
            "10",
            "--call-glue",
            "-1",
            expect=2,
        )
        assert "sizes must be non-negative" in out

        # Census: an overlay-only routine and its static helper move together;
        # a resident-called routine with caller cleanup and an IX epilogue does not.
        def routine(body: bytes, size: int) -> bytes:
            return body + bytes(size - len(body) - 1) + b"\xc9"

        def call(addr: int) -> bytes:
            return bytes((0xCD, addr & 0xFF, addr >> 8))

        layout = (("_main", 0x8000, 32), ("_move_me", 0x8020, 40), ("_helper", 0x8048, 32),
                  ("_shared", 0x8068, 32), ("_rodata_tbl", 0x8088, 8), ("_dead", 0x8090, 24),
                  ("_ovl_table_fn", 0x80A8, 32), ("_cross_ovl", 0x80C8, 32))
        at = {name: addr for name, addr, _ in layout}
        bodies = {
            "_main": (
                b"\x21\x34\x12\xe5" + call(at["_shared"]) + b"\xf1\xe5" + call(at["_shared"]) + b"\xf1"
                + b"\xc4" + at["_shared"].to_bytes(2, "little") + b"\xf1"
                + call(at["_dead"])[:0]  # no call to _dead
                + call(at["_ovl_table_fn"])[:0]
            ),
            "_move_me": b"\xc5" + b"\x00" * 10 + call(at["_helper"]) + b"\xc1\xc9",
            "_helper": b"",
            "_shared": bytes.fromhex("ddf9dde1c9"),
            "_rodata_tbl": b"\x01\x02\x03\x04\x05\x06\x07\x08",
            "_dead": b"",
            "_ovl_table_fn": b"",
            "_cross_ovl": b"",
        }
        census = root / "census"
        census.mkdir()
        (census / "code.bin").write_bytes(b"".join(
            bodies[n] if n == "_rodata_tbl" else routine(bodies[n], s)
            for n, _, s in layout
        ))
        # OVL1 calls _move_me, calls _cross_ovl with 5-byte SDCC stack cleanup (ld hl,6; add hl,sp; ld sp,hl),
        # and references _ovl_table_fn via a 16-bit table word (after 0x00 so it is not a strong ref).
        ovl1_bytes = (
            b"\x00" + call(at["_move_me"])
            + call(at["_cross_ovl"]) + bytes.fromhex("21060039f9")
            + b"\xc9\x00" + at["_ovl_table_fn"].to_bytes(2, "little")
        )
        # OVL2 references _cross_ovl only weakly via a 16-bit table entry.
        ovl2_bytes = b"\xc9\x00" + at["_cross_ovl"].to_bytes(2, "little")
        (census / "ovl.bin").write_bytes(ovl1_bytes)
        (census / "ovl2.bin").write_bytes(ovl2_bytes)
        (census / "game.map").write_text("".join(
            f"{name:31} = ${addr:04X} ; addr, public, , m_c, {'rodata_compiler' if name == '_rodata_tbl' else 'code_compiler'}, m.c:1\n"
            for name, addr, _ in layout), encoding="ascii")
        out = run(str(SKILL / "scripts" / "winner_census.py"), "--map", str(census / "game.map"),
                  "--bin", str(census / "code.bin"), "--origin", "0x8000",
                  "--overlay", f"OVL1={census / 'ovl.bin'}",
                  "--overlay", f"OVL2={census / 'ovl2.bin'}", "--min-bytes", "3")
        moves = out.split("[overlay_only]", 1)[1].split("[unreferenced]", 1)[0]
        unref = out.split("[unreferenced]", 1)[1].split("[abi_cleanup]", 1)[0]
        abi = out.split("[abi_cleanup]", 1)[1].split("[frame_idioms]", 1)[0]
        assert "-> OVL1: 104 B" in moves and "_helper (m_c) with _move_me" in moves, out
        assert "_ovl_table_fn (m_c) [weak refs 1: check tables]" in moves, out
        assert "_cross_ovl" not in moves, out
        assert "_shared" not in moves, out
        assert "_dead" in unref and "_ovl_table_fn" not in unref and "_cross_ovl" not in unref, out
        assert "2 B over   2 sites  _shared" in abi, out
        assert "_helper" not in abi, out
        assert "5 B over   1 sites  _cross_ovl [1-site: fastcall only]" in abi, out
        assert "1 x ld sp,ix; pop ix; ret" in out and "(resident net ~-3 B)" in out, out

        # Regression checks for Batch 3.1 scanner fixes.
        ram_out = run(
            str(SKILL / "scripts" / "net_compression_check.py"),
            "--original", "1000", "--packed", "400", "--decoder", "69",
            "--workspace", "512", "--pressure-target", "RAM_peak",
        )
        assert "claim_value: 512.00" in ram_out, ram_out

        # Uppercase CODE section, CRT call attribution, and fall-through protection in winner_census.
        upper = root / "upper_census"
        upper.mkdir()
        # 4 bytes CRT before _entry at 0x8004: call _crt_only (0x8020)
        crt_bytes = call(0x8020) + b"\xc9"
        entry_bytes = b"\x00" * 27 + b"\xc9"  # 0x8004..0x8020 (28B)
        crt_only_bytes = b"\x00" * 31 + b"\xc9"  # 0x8020..0x8040 (32B)
        fall_src_bytes = b"\x00" * 32  # 0x8040..0x8060 (no ret -> falls into _fall_tgt)
        fall_tgt_bytes = b"\x00" * 31 + b"\xc9"  # 0x8060..0x8080 (32B)
        (upper / "code.bin").write_bytes(crt_bytes + entry_bytes + crt_only_bytes + fall_src_bytes + fall_tgt_bytes)
        (upper / "ovl.bin").write_bytes(call(0x8020) + call(0x8060) + b"\xc9")
        (upper / "game.map").write_text(
            "_entry    = $8004 ; addr, public, , m, CODE_USER, m.c:1\n"
            "_crt_only = $8020 ; addr, public, , m, CODE_USER, m.c:2\n"
            "_fall_src = $8040 ; addr, public, , m, CODE_USER, m.c:3\n"
            "_fall_tgt = $8060 ; addr, public, , m, CODE_USER, m.c:4\n",
            encoding="ascii",
        )
        uc = run(str(SKILL / "scripts" / "winner_census.py"), "--map", str(upper / "game.map"),
                 "--bin", str(upper / "code.bin"), "--origin", "0x8000",
                 "--overlay", f"OVL={upper / 'ovl.bin'}", "--min-bytes", "3")
        assert "_entry" in uc.split("[mass]", 1)[1].split("[overlay_only]", 1)[0], uc
        uc_moves = uc.split("[overlay_only]", 1)[1].split("[unreferenced]", 1)[0]
        assert "_crt_only" not in uc_moves and "_fall_tgt" not in uc_moves, uc_moves

        # Outlining candidates: 4 routines sharing an 8-byte non-idiom body with distinct tails.
        outline_dir = root / "outline_census"
        outline_dir.mkdir()
        shared_body = bytes.fromhex("7e234f7e234709e5")
        tails = (b"\x00\xc9", b"\x3c\xc9", b"\x3d\xc9", b"\x37\xc9")
        out_bins = [shared_body + tail for tail in tails]
        (outline_dir / "code.bin").write_bytes(b"".join(out_bins))
        addr = 0x8000
        out_map_lines = []
        for idx, chunk in enumerate(out_bins, start=1):
            label = f"_fn{idx}"
            out_map_lines.append(f"{label:31} = ${addr:04X} ; addr, public, , m, CODE_USER, m.c:{idx}\n")
            addr += len(chunk)
        (outline_dir / "game.map").write_text("".join(out_map_lines), encoding="ascii")
        ol_out = run(
            str(SKILL / "scripts" / "winner_census.py"),
            "--map", str(outline_dir / "game.map"),
            "--bin", str(outline_dir / "code.bin"),
            "--origin", "0x8000",
            "--min-bytes", "8",
        )
        ol_sec = ol_out.split("[outline_candidates]", 1)[1]
        assert "11 B net" in ol_sec and "4 x  8 B call-helper" in ol_sec, ol_sec
        assert "7e 23 4f 7e 23 47 09 e5" in ol_sec, ol_sec
        assert "  8 B net" not in ol_sec, ol_sec  # redundant 7-byte substrings suppressed

        # deadcode_scan: qualified C definitions/prototypes and EXTERN lines in ASM.
        dc = root / "dc_qual"
        dc.mkdir()
        (dc / "hdr.h").write_text("void dead_proto(uint8_t a) __z88dk_fastcall;\n", encoding="ascii")
        (dc / "code.c").write_text(
            "static void dead_fast(uint8_t a) __z88dk_fastcall { (void)a; }\n"
            "int main(void) { return 0; }\n",
            encoding="ascii",
        )
        (dc / "stub.asm").write_text("EXTERN _dead_proto\nPUBLIC _asm_live\n_asm_live:\n  ret\n", encoding="ascii")
        dc_out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(dc))
        assert "dead_fast:" in dc_out.split("[possible_unreferenced_symbols]", 1)[1], dc_out

        many_calls = root / "many_calls.asm"
        many_calls.write_text(
            "".join(f"  call fn{i:03}\nfn{i:03}: ret\n" for i in range(200, -1, -1))
            + "  call _fn200\n",
            encoding="ascii",
        )
        out = run(str(SKILL / "scripts" / "deadcode_scan.py"), str(many_calls))
        targets = out.split("[call_targets]\n", 1)[1].split("\n\n", 1)[0].splitlines()
        assert targets == ["fn200: 2"] + [f"fn{i:03}: 1" for i in range(199)], targets

        # libpull_scan: comment mentioning sccz80 does not hide SDCC helpers.
        lp = root / "lp_sdcc"
        lp.mkdir()
        (lp / "Makefile").write_text("CC = zcc +zx -compiler=sdcc\n", encoding="ascii")
        (lp / "app.c").write_text("/* port from sccz80 */\nint f(int a, int b) { return a * b; }\n", encoding="ascii")
        (lp / "app.map").write_text("__mulint = $8010 ; addr, public, , crt0, code_crt, crt0.asm:1\n", encoding="ascii")
        lp_out = run(str(SKILL / "scripts" / "libpull_scan.py"), str(lp), str(lp / "app.map"))
        assert "__mulint" in lp_out, lp_out

        print("smoke ok")
        return 0
    finally:
        if str(root).startswith(tempfile.gettempdir()):
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
