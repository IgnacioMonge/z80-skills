"""Deterministic Z80 routine equivalence gate using sjasmplus and z88dk-ticks."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TicksSpec:
    routine: str
    vectors: list[dict[str, Any]] = field(default_factory=list)
    check_regs: list[str] = field(default_factory=lambda: ["a", "bc", "de", "hl", "sp"])
    flag_mask: int = 0
    max_cycles: int = 200000
    harness_org: int = 0xF000

    def observation_keys(self) -> list[str]:
        if not isinstance(self.check_regs, list) or any(not isinstance(r, str) for r in self.check_regs):
            raise ValueError("check_regs must be a list of register names")
        keys = [r.lower() for r in self.check_regs]
        unsupported = set(keys) - {"a", "f", "bc", "de", "hl", "sp"}
        if unsupported:
            raise ValueError(f"unsupported check_regs: {', '.join(sorted(unsupported))}")
        if not isinstance(self.flag_mask, int) or not 0 <= self.flag_mask <= 0xFF:
            raise ValueError("flag_mask must be an integer from 0 to 255")
        if self.flag_mask and "f" not in keys:
            keys.append("f")
        if not (set(keys) - {"f"}) and not self.flag_mask:
            raise ValueError("check_regs and flag_mask must select at least one observable bit")
        return keys


def _run_vector(
    asm_tool: str,
    ticks_tool: str,
    bin_bytes: bytes,
    origin: int,
    routine_addr: int,
    vec: dict[str, Any],
    spec: TicksSpec,
    work_dir: Path,
    tag: str,
) -> tuple[dict[str, int] | None, str]:
    snap_addr = spec.harness_org + 0x80
    a = int(vec.get("a", 0)) & 0xFF
    f = int(vec.get("f", 0)) & 0xFF
    bc = int(vec.get("bc", 0)) & 0xFFFF
    de = int(vec.get("de", 0)) & 0xFFFF
    hl = int(vec.get("hl", 0)) & 0xFFFF
    af = (a << 8) | f

    harness_asm = (
        f"    org {spec.harness_org}\n"
        f"    ld sp,{spec.harness_org - 2}\n"
        f"    ld hl,{af}\n"
        f"    push hl\n"
        f"    pop af\n"
        f"    ld bc,{bc}\n"
        f"    ld de,{de}\n"
        f"    ld hl,{hl}\n"
        f"    call {routine_addr}\n"
        f"    ld ({snap_addr + 8}),sp\n"
        f"    ld sp,{snap_addr + 8}\n"
        f"    push hl\n"
        f"    push de\n"
        f"    push bc\n"
        f"    push af\n"
        f"    ld a,$5a\n"
        f"    ld ({snap_addr + 10}),a\n"
        f"end_marker:\n"
        f"    nop\n"
    )
    src = work_dir / f"{tag}_harness.asm"
    hbin = work_dir / f"{tag}_harness.bin"
    img = work_dir / f"{tag}_mem.bin"
    out_ram = work_dir / f"{tag}_out.bin"
    src.write_text(harness_asm, encoding="ascii")

    res = subprocess.run(
        [asm_tool, "--nologo", f"--raw={hbin}", str(src)],
        capture_output=True, text=True, timeout=15,
    )
    if res.returncode != 0:
        return None, f"sjasmplus failed: {(res.stdout + res.stderr).strip()}"
    harness_bytes = hbin.read_bytes()
    end_addr = spec.harness_org + len(harness_bytes) - 1

    mem = bytearray(65536)
    mem[origin : origin + len(bin_bytes)] = bin_bytes
    if "mem_addr" in vec and "mem_bytes" in vec:
        maddr = int(vec["mem_addr"])
        mbytes = bytes.fromhex(str(vec["mem_bytes"]))
        if maddr < 0 or maddr + len(mbytes) > 65536:
            return None, f"vector mem_addr {maddr:#x} out of 64K range"
        mem[maddr : maddr + len(mbytes)] = mbytes
    mem[spec.harness_org : spec.harness_org + len(harness_bytes)] = harness_bytes
    mem[snap_addr : snap_addr + 11] = b"\x00" * 11
    img.write_bytes(mem)

    ticks_res = subprocess.run(
        [
            ticks_tool, "-mz80",
            "-pc", f"{spec.harness_org:x}",
            "-start", f"{spec.harness_org:x}",
            "-end", f"{end_addr:x}",
            "-counter", str(spec.max_cycles),
            "-output", str(out_ram),
            str(img),
        ],
        capture_output=True, text=True, timeout=15,
    )
    if ticks_res.returncode != 0 or not out_ram.is_file():
        return None, f"z88dk-ticks failed: {(ticks_res.stdout + ticks_res.stderr).strip()}"
    ram = out_ram.read_bytes()
    if ram[snap_addr + 10] != 0x5A:
        return None, "did not reach return canary (timeout/crash)"

    return {
        "f": ram[snap_addr] & spec.flag_mask,
        "a": ram[snap_addr + 1],
        "bc": int.from_bytes(ram[snap_addr + 2 : snap_addr + 4], "little"),
        "de": int.from_bytes(ram[snap_addr + 4 : snap_addr + 6], "little"),
        "hl": int.from_bytes(ram[snap_addr + 6 : snap_addr + 8], "little"),
        "sp": int.from_bytes(ram[snap_addr + 8 : snap_addr + 10], "little"),
    }, ""


def verify_routine_ticks(
    spec: TicksSpec,
    base_bin: Path,
    base_addr: int,
    cand_bin: Path,
    cand_addr: int,
    origin: int,
) -> tuple[str, str]:
    """Run base and candidate routines over spec.vectors in z88dk-ticks.

    Returns (status, detail) where status is 'EQUIVALENT', 'DIVERGENT', or 'SKIP'.
    Invalid observation settings raise ValueError before invoking external tools.
    """
    keys = spec.observation_keys()
    asm_tool = shutil.which("sjasmplus")
    ticks_tool = shutil.which("z88dk-ticks")
    if not asm_tool or not ticks_tool:
        return "SKIP", "sjasmplus or z88dk-ticks unavailable"
    if not spec.vectors:
        return "SKIP", "no vectors configured"

    base_bytes = Path(base_bin).read_bytes()
    cand_bytes = Path(cand_bin).read_bytes()
    max_len = max(len(base_bytes), len(cand_bytes))
    if origin < 0 or origin + max_len > 65536:
        return "SKIP", f"binary range [{origin:#06x}, {origin + max_len:#06x}) outside 64K"
    h_lo, h_hi = spec.harness_org - 256, spec.harness_org + 256
    if h_lo < 0 or h_hi > 65536:
        return "SKIP", f"harness_org {spec.harness_org:#06x} out of 64K safe window"
    if h_lo < origin + max_len and h_hi > origin:
        return "SKIP", f"harness_org {spec.harness_org:#06x} overlaps binary range"

    with tempfile.TemporaryDirectory(prefix="shrink-ticks-") as tmp:
        wdir = Path(tmp)
        for idx, vec in enumerate(spec.vectors):
            base_out, base_err = _run_vector(asm_tool, ticks_tool, base_bytes, origin, base_addr, vec, spec, wdir, f"base_{idx}")
            if base_out is None:
                return "SKIP", f"baseline harness vector #{idx} aborted: {base_err}"
            cand_out, cand_err = _run_vector(asm_tool, ticks_tool, cand_bytes, origin, cand_addr, vec, spec, wdir, f"cand_{idx}")
            if cand_out is None:
                return "DIVERGENT", f"vector #{idx} ({vec}): candidate {cand_err}"
            b_cmp = {k: base_out[k] for k in keys}
            c_cmp = {k: cand_out[k] for k in keys}
            if b_cmp != c_cmp:
                return "DIVERGENT", f"vector #{idx} ({vec}): base={b_cmp} != cand={c_cmp}"

    return "EQUIVALENT", f"z88dk-ticks verified {len(spec.vectors)} vectors"
