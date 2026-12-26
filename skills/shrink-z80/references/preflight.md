# Preflight

Measure first. Size work without a baseline drifts into folklore.

## Capture the build profile

Record these items before a `scan`:

- compiler, assembler, and linker path or command
- optimization flags such as `-SO`, `--opt-code-size`, `--fomit-frame-pointer`, `-startup`, `-clib`, `-zorg`
- SDCC/z88dk convention flags such as `--sdcccall`, `--reserve-regs-iy`, `--max-allocs-per-node`, `--peep-asm`, `--list`
- copt or peephole rules in the build
- presence of `.map`, `.sym`, `.lst`, generated `.asm`, and split/overlay binaries
- compression tools, readers and generated assets already present, including
  ZX0 version/direction, TramaZX marker and dictionary, ZX7, LZSA and RLE
- current `CODE`, `DATA`, `BSS`, stack-top, and stack-gap symbols if a `.map` exists
- overlay or banked layout constraints
- for standalone SDCC or sccz80, exact map/listing dialect and whether section/symbol/helper sizes are parser-recognized or manual-only

## Use scripts

- Run `<python> "$SKILL_DIR/scripts/preflight_scan.py" <scope>` when the build configuration is spread across multiple files.
- Run `<python> "$SKILL_DIR/scripts/map_summary.py" <mapfile>` whenever a `.map` is selected; if several maps exist, choose explicitly or use `--all` for comparison.
- In `preflight` mode stop after the profile. For linked analysis use the census and threshold rules in [dispatcher](dispatcher.md#baseline).
- Run `<python> "$SKILL_DIR/scripts/libpull_scan.py" <scope> [map]` when the census or user points at library/helper drag.

## Baseline note

Prefer a short baseline block before findings:

```text
Toolchain: zcc + sdcc + z80asm
Flags: -SO3 --opt-code-size --fomit-frame-pointer -clib=sdcc_iy -startup=31
Artifacts: .map yes, .sym yes, .lst no, generated .asm yes, .rul yes
Stack top: $FF58
BSS end: $F486
Gap: 210 bytes
Compression/tools: zx0 yes, custom RLE no
```

If a value is unknown, say `unknown`. Do not fake precision.

## Hard contract

- Obey `hard-contract.md`: current-code evidence only; primary read-only;
  disposable measurement worktrees deleted at end of run by default.
- Record artifact freshness: map/listing mtime vs sources in scope.


## Hard-contract scripts

- Run bundled `$SKILL_DIR/scripts/artifact_freshness.py <scope>` before any
  EXACTO claim from `.map`/`.lst`/binaries.
- Run bundled `$SKILL_DIR/scripts/map_summary.py <map>` and read
  `[resident_vs_banked_heuristic]` and `[crt_startup_drag]` before micro work that relies on linked evidence.
- If freshness is STALE: rebuild in a disposable worktree or mark REQUIERE BUILD.

## Freshness modes (P3)

- Default: `artifact_freshness.py` **per-unit** (same unit, unmarked shared trees,
  and recursively reachable literal source-relative includes/build-file paths,
  even outside the scope). Literal build `-I` directories resolve quoted and
  angle includes; unused headers in independent units stay unrelated, and system
  headers without a declared local search path are not marked missing.
  Unknown C conditions keep all possible include branches. Use the actual
  build dependencies to rule out a header from an inactive configuration.
- Monorepo: independent marked units do not force STALE unless referenced.
  Unresolved local includes or cross-unit build paths prevent FRESH; rebuild or
  provide resolved dependencies for dynamic build expressions.
- Strict: `--mode global` or CI `--touched path...`.
- Net claims: run `net_compression_check.py` with measured integers (Net_storage vs RAM_peak_delta).
