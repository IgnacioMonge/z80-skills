# Toolchain

## Analysis Build Rules

A professional analysis build may differ from release only when labeled as analysis.

Useful zcc/z88dk flags and concepts:

- `-m`: map
- `--list`: listings
- `--no-cleanup`: keep intermediates
- `--c-code-in-asm`: correlate C and ASM, but analysis-only because it may affect sccz80 optimization
- `-Ca`, `-Cl`, `-Cs`: pass options to assembler/linker/compiler
- `--split-bin`: section/bin attribution when available
- sections/segments for code/data placement

SDCC/zsdcc introspection (also load `z88dk-sdcc-abi.md` when changing linkage or inline asm):

- `--i-code-in-asm`
- `--dump-i-code`
- `--dump-graphs`
- `--dumpraw`
- `--cyclomatic`
- `--peep-file`
- `--peep-return` (compacts exit/return blocks; disabled automatically when `--debug` is active)
- `--lospre-unsafe-read` (permits speculative reads during redundancy elimination; **unsafe** with memory-mapped I/O, contended ports, or paged banks with read side effects)
- `--codeseg`, `--constseg`

sjasmplus ASM-first standard:

- `--lst`
- `--lstlab`
- `--sym`
- `--sld`
- CSPECTMAP / LABELSLIST when useful
- Lua/codegen only as build-time generated artifact with source generator tracked

## Toolchain Matrix

Only run with approval or in measurement mode.

Compare one variable at a time:

- sccz80 O-levels
- zsdcc SO-levels
- analysis vs release instrumentation
- custom copt/peephole rule
- section placement

Do not mix CRT/clib/compiler/flags changes in one experiment.

## Linked Runtime And Initialization

For size/load-time pressure, inspect the selected CRT, console, heap and
format converters in the linked map. Remove only unused features through
existing toolchain controls; exact options depend on the installed version
and library. Do not replace working I/O with dummy stubs unless its callers
are proved unreachable. Check boot, error paths and return-to-host behavior.

On ROM targets, initialized mutable data may occupy both a ROM initializer
and RAM. Truly immutable data can live in a read-only section; verify the
compiler's actual placement and pointer contract. Skipping BSS clearing breaks
C's zero-initialization guarantee unless every affected value is initialized
before any read, including ISR/runtime reads. Prefer eliminating unused data
or narrowing initialization rather than disabling it globally. Compare final
ROM, resident RAM, boot time and cold-path functionality; keep the original
CRT/sections when those invariants cannot be proved.
Source: [z88dk runtime and section guidance](https://github.com/z88dk/z88dk/wiki/WritingOptimalCode).

### Classic 128K Banked Programs

[z88dk's Spectrum platform documentation](https://github.com/z88dk/z88dk/wiki/Platform---Sinclair-ZX-Spectrum#128k-program-generation)
documents classic `+zx` banked code/data and banked TAP packaging; Next uses
`+zxn`. Its classic-library `#pragma bank` convention is not a universal
SDCC/newlib ABI. Verify the installed CRT, compiler, sections, generated calls
and loader before choosing a recipe. Count resident glue and padding as well
as bank contents; retain an existing runtime that already fits the layout.

Record boot mode, ROM, paging-lock state, loaded bank ranges, entry map, stack,
interrupt state and return-to-firmware policy. A locked 48 BASIC entry cannot
be unlocked by another write. A snapshot starting after loading does not prove
that a TAP/TZX loader loads every bank or survives its own writes. Validate
the delivery artifact from its real entry path, including failure exits and
final mapping. Use the [hardware paging contract](zx-spectrum-hardware.md#128k--paging)
for latch fields, physical aliases and extended modes.

## z88dk-copt

Use as a possible MEDIUM lane when repeated generated-ASM patterns are proven.

Good copt targets:

- consecutive byte loads/stores
- repeated stack shuffle
- redundant sign/zero extension
- repeated `call; ret`
- repeated address recomputation

Do not propose copt from one isolated pattern.

## MDL Z80 Optimizer

Use as optional external evidence, not as a blind patcher.
Options below were checked against
[santiontanon/mdlz80optimizer](https://github.com/santiontanon/mdlz80optimizer/tree/3004430f67f17013dc47127fd14d8640fbf08b6f)
(Apache-2.0).

Useful concepts:

- call graph
- function stats
- expanded annotated ASM
- hotspot execution when harness exists
- peephole pattern discovery

Before trusting a run:

- Pass `-cpu z80`, or `-cpu z80n` for Next; the default `z80msx` uses MSX timing.
- Pass the source `-dialect` (`sjasmplus`, `pasmo`, `sdcc`, `sdasz80`, ...); there is no z88dk z80asm dialect. Only `sdcc` and `sdasz80` exclude the patterns tagged `sdcc-unsafe`.
- Pass `-po-ldo` while code still changes: it disables rewrites that depend on current label values.
- Mark self-modified instructions, unresolved `jp (hl)` tables and protected blocks with `mdl:self-modifying`, `mdl:jumptable` and `mdl:no-opt-start`/`mdl:no-opt-end`.
- Review `-po` console proposals (and `-popotential`) one by one against `asm-micro.md` and the routine contract.
- `-so` accepts a result after `-so-checks` random tests (10000 by default). Treat it as a candidate that still needs proof, not as equivalence.

[`pbo-patterns.txt`](https://github.com/santiontanon/mdlz80optimizer/blob/3004430f67f17013dc47127fd14d8640fbf08b6f/src/main/resources/data/pbo-patterns.txt)
holds 187 rewrites, each with its dead-register, dead-flag and stack
constraints; consult it as a rule source for micro proposals.

Reject whole-file autopatching, including `-asm` output (it expands macros and includes), unless user explicitly asks and validation is strong.

## Other Tools

- z88dk-z80nm: object/library symbol inventory
- z88dk-dis: post-link symbolic disassembly
- z88dk-ticks: microbench kernels (no ULA contention)
- Fuse `--profile-map` / `profile2map` and ZEsarUX profiler: real T-state profiling (with Spectrum contention) mapped to `.map` symbols plus dead-code coverage
- `strop` (`omarandlorraine/strop`): stochastic/brute-force Z80 superoptimizer for pure <10-instruction leaf kernels (models no ABI/contention; require exhaustive domain equivalence checks)
- `upeepz80` (`avwohl/upeepz80`): external lowercase-ASM peephole optimizer (`jp`->`jr`, `djnz`, dead stores, tail calls); verify assembler dialect and flag/register liveness before keeping output
- `RASM` (`EdouardBERGE/rasm`): fast assembler with built-in inline crunchers (`LZ48/49`, `ZX0`, `LZSA1/2`, `aPLib`, `Exomizer`); use when the project already builds with RASM
- `SingleStepTests/z80` + Z3/SMT: hardware-derived single-step CPU vectors + formal equivalence verification for pure ASM leaf kernels (upgrade path beyond LLM-only review in `tools/shrink-agent`)
- DeZog: source/listing debug with z88dk/sld artifacts
- Emulicious: methodology reference for profiler/coverage on Z80-like systems
- Spectrum Analyser: frame trace/memory diff/I/O analysis reference
- Scope exclusions: `jacobly0/llvm-project` (`ez80-clang`) + `fasmg` (LTO/machine outlining) target eZ80/TI-84 CE pipelines rather than classic Z80/Spectrum defaults; `oisee/z80-optimizer` (CUDA) is not recommended (GPU dependency and unverified outputs recorded in `antique-toy-review.md`).

## Listings Missing

If `.lst`/`.lis`/`.sld` is missing:

- use map + source + known lib pulls
- propose listing generation as measurement step
- cap confidence for codegen claims

## Build Artifacts

Prefer fresh artifacts:

- map
- sym/sld
- lst/lis
- generated asm/opt
- size report
- overlay/bank report
- build log
- tap/bin/ovl/dat sizes

If stale, run one baseline build in a detached disposable worktree outside the
primary tree before claiming measured deltas.

## Tool Coverage Rule

Do not invent tool commands. Map memory-contention checks to
`"$SKILL_DIR/scripts/contention_audit.py"`; treat any unbundled size or CPU-detection helper
as a future idea, not a runnable command.

Prefer this evidence stack when available:

- z88dk/zcc: `-m`, `--list`, `--no-cleanup`, `--split-bin`, z80asm map/listing outputs.
- SDCC/zsdcc: `--dump-i-code`, `--dump-graphs`, `--cyclomatic`, `--i-code-in-asm`, `--peep-file`.
- sjasmplus: `--lst`, `--lstlab`, `--sym`, `--sld`, CSPECTMAP/LABELSLIST.
- MDL: call graph, function stats, expanded ASM, execution/hotspot reports when a harness exists.
- z88dk-ticks: deterministic microbench for small kernels.
- DeZog/Fuse/Spectrum Analyser/real hardware: runtime validation where timing, ULA, I/O, or compatibility matters.
- pasmo/WLA-DX/RGBDS: parse their maps/symbols conservatively; use as compatibility models, not Spectrum defaults.

If no profiler exists, use the fallback ladder in `measurement.md`:

1. fresh map/listing + static T-state estimate;
2. microbench isolated kernel with ticks/MDL;
3. FRAMES or border timing on Spectrum/emulator;
4. hardware/manual timing for UART, tape/disk, ULA, floating bus, and contention claims.
