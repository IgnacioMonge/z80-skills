# Size Playbook Extended (Z80 / Spectrum / demoscene)

Idea bank only. Every item is a **search seed**. Promote only with
`hard-contract.md` proof against **current** project source/artifacts.

Use after the safe attack order (`arch` -> `libpull` -> `deadcode/refactor` ->
`data` -> `micro` -> `dedup`). For black-belt, combine with
`size-blackbook.md`; use `external-research.md` only for evidence-selected
questions. Mark `EXPERIMENTAL` where noted.

## A. Resident vs banked accounting (128K / Next / overlays)

- Count **resident low-RAM** separately from **paged banks**. A 2 KB win in a
  bank that is never co-resident with the tight bank is not a win for the
  pressure target that actually fails.
- Prefer moving cold code (menus, loaders, debug, level compilers) into banks
  or overlays; keep ISR, bank-switch stubs, and hot draw paths resident.
- divMMC/esxDOS and +3DOS can shadow low memory: any ROM-pool or fixed-address
  trick must state the paging window where it is valid.
- Spectrum Next: separate **classic Z80** path from **Z80N** path. Do not claim
  a Next-only opcode saving on a 48K target in a multi-target project.

## B. CRT / startup / .dot / esxDOS footprint

- Wrong `-startup` / CRT often costs more than any micro pass. Measure CRT and
  library chunks from the `.map` before rewriting gameplay code.
- Dot-commands and small esxDOS tools: treat **total resident ceiling** as the
  product metric; prefer `__z88dk_fastcall` / naked ASM leaves, no `printf`,
  no malloc, minimal FILE plumbing.
- Custom `crt0` that drops unused RST handlers, stream init, or heap can beat
  months of micro-optimizing game code — only with target proof.

## C. IM2 and interrupt table cost

- Full IM2 vector page is a classic **257-byte** (or 256+1) tax. Alternatives:
  single-byte fill page + one ISR pointer pattern; share vector page with other
  aligned data when hardware allows; IM1 + patch if timing allows.
- Shadow registers: document **owner** (main vs ISR). Free `exx` storage is not
  free if the ISR already claimed it.
- Frame ISR that only sets a flag + bottom-half work can delete duplicated
  poll code across modules (arch win, not micro).

## D. Display file, attributes, and render size

- Spectrum bitmap H-increment / third-block layout: a correct `next_line` of a
  few bytes can delete large address tables; wrong next-line rewrites are
  regressions — prove against current draw loops.
- Attribute-plane design: solid rows, pre-striped attrs, clash-as-style, and
  attr-only animations often remove bitmap data and draw code together.
- Half-buffer / row-buffer / tile-cache: trade 256-2048 B of RAM for deleting
  general clippers; count **net** CODE+BSS.
- Dirty rectangles / tile stamps / name-table indirection: usually beat
  full-screen clears; require current frame-loop evidence.
- Compiled sprites and stack blitters: already in forum/external docs; always net
  decoder/clip fallback/SP+DI proof on **this** renderer.
- Timex hi-res / Next layer2 / ULA+ layer modes: different size tradeoffs —
  do not port 48K screen tricks blindly.

## E. Z80N (Spectrum Next) size surface

When the target matrix includes Next and policy allows Z80N:

- `mul d,e` (`ED 30`, 2 B / 8 T) deletes software multiply helpers on Next-only builds.
- `add hl,a` / `add de,a` / `add bc,a`, `swapnib`, `mirror a`, `test imm8`, `pixeldn`, `pixelad`, `jp (c)`, and `ldirx`/`ldpirx` save bytes across math, bitops, and graphics.
- `push imm16` (`ED 8A hi lo`) is **big-endian** — verify byte order in generators/SMC. See [Z80N Next reference](../../optimize-z80/references/z80n-next.md).
- Keep a **classic fallback** size for multi-target; Next-only wins must not bust 48K ceilings (multi-target gate).

## F. Compression and asset pipelines (net accounting)

- Codecs to compare when tooling exists:
  - **ZX0**. Keep the project's packer, direction, flags and reader as the control.
    Identify Classic v1 (69 B here) versus v2 (68 B) from the code. Match that
    format when trying [Salvador](https://github.com/emmanuel-marty/salvador)
    or [TramaZX](../../../tools/tramazx/README.md) with the existing reader.
  - **TramaZX Compact**. For many independent forward streams, compare a
    shared end marker per reader. For related assets also try a dictionary
    immediately before the output. Follow the procedure below.
  - **ZX2 / ZX5**: `ZX2` drops to ~48–56 B depacker for extreme tiny-resident budgets (lower ratio on large blobs); `ZX5` adds multi-offset matching (88 B std / 158 B turbo, **clobbers `HL'`**: unsafe across BASIC/ISR unless owned).
  - **upkr** (`exoticorn/upkr` + Ped7g Z80 depacker): LZ + rANS achieving Shrinkler-class ratios (supersedes Shrinkler on Z80), at the cost of much slower decompression and probability-state RAM workspace.
  - **apultra / LZ48 / LZ49 / LZSA / Exomizer / megaLZ / Bitfire-style**: `apultra` (optimal aPLib); `LZ48`/`LZ49` (~83–110 B depackers) and `LZSA1` favor maximum decode speed when load CPU time dominates. Prefer what the **project already ships**.
- Net_storage = original - (packed + decoder share + call glue).
  Include stored dictionaries, tables and alignment in packed bytes once.
  Report exclusive workspace/stack separately as RAM_peak_delta; never fold
  storage and peak-RAM domains or report packed size alone.
- In-place decompress into screen or into a buffer that becomes gameplay RAM
  (self-destructing load) is often the real win.
- Shared decoder for many assets beats per-asset micro-formats.
- Token/bytecode for UI, cutscenes, enemy scripts, and level events: count
  interpreter once; reject if only 1-2 streams exist.
- Generate assets at build time (PC tools) rather than shipping general
  runtime editors/packers.

### Comparing TramaZX with ZX0

1. Resolve `$SKILL_DIR/../../tools/tramazx` from the physical skill path.
   Use the [build commands and ASM examples](../../../tools/tramazx/README.md)
   in the disposable worktree required by `hard-contract.md`. Keep original
   inputs and outputs intact.
   If the loader is fixed, compare only its matching forward mode (default
   Classic or `--v2`) without a new prefix. Keep ZX0 for backwards streams.
2. If the reader can change, try `--compact 2` on small blocks and a larger
   marker on long-distance matches. Compare totals for one N per reader.
   Use `DEFINE TRAMAZX_END N` on the ZX (73 B, 71 B for N=255). Use
   `DEFINE TRAMAZX_SHORT` (69 B, 68 B for N=2) only if **every** block
   passes `--compact N --short` in the build.
3. If related blocks share a stable destination, train on the PC with
   `--train <limit> <dict> <samples...>` and repack with `--dict <dict>`.
   For a tighter RAM budget, compare smaller limits using `--train-best`
   with the reader flags first (e.g. `--compact 17 --short --train-best`).
   For a final size pass, try the slower `--train-max` search.
   To try a smaller limit, pass `--dict previous.dict` before `--train-max`
   and write the result to a separate file.
   Both score the dictionary plus all packed samples. Compare stream bytes
   separately when reducing the prefix budget. Repack every dependent
   block after a change. Check padding, overlap and the largest block again.
   Prove the exact prefix stays mapped through `DE-1` for every call.
   Charge its storage once per copy and report its live RAM separately.
4. Verify each block with its actual ASM reader, including delta, end pointers,
   output bounds, stack and bank mapping. Compare rebuilt artifacts, peak RAM
   and decode time. A smaller stream alone cannot establish a freed bank.
   Keep the existing format on a tie or if a required check fails.

### Compressibility-oriented code layout

Apply **only** when the declared pressure target is **packed storage** (TAP,
disk, or compressed cartridge payload); **reject** when the pressure target is
uncompressed resident RAM. For packed executables (under `ZX0` or `upkr`),
consistent register allocation across similar routines, avoiding one-off clever
tricks that break LZ matches, and empirically testing `JR` (identical short-loop
offsets repeat) vs `JP` (shared targets vs address entropy) can reduce packed
bytes even if raw uncompressed bytes rise slightly. Always verify via
`net_compression_check.py`.

## G. Math, tables, and generative data

- Quarter-wave / symmetric sine, delta maps, nibble pair packing, mirrored
  tiles, procedural fonts (3x5, 4x8) vs full 768 B ROM font copy.
- Strength reduction catalog: x3/5/6/10/20 via shifts+adds; replace `%` power
  of two with masks; avoid SDCC helper pulls (`__mulint`, `__divuint`, etc.).
- Bresenham / DDA shared between line, ray, and slide-move paths.
- ROM calculator (Spectrum) is usually a size **loss** except rare cases; treat
  as REJECTED_TRAP unless map shows it already linked and shared.

## H. Control-flow and dispatch density

- `call foo; ret` -> `jp foo` under the [tail-call preconditions](asm-micro.md#safe-local-patterns); shared tails; fall-through state machines.
- Relative offset tables (1 byte) vs absolute vectors (2 bytes) inside a page.
- Stack dispatch (`push hl; ret`) vs `jp (hl)` under register pressure.
- Sparse `switch`: SDCC tables can be worse than explicit cascades — inspect
  **generated** ASM of the current build, not source aesthetics.
- RST amortization and bytecode VMs: break even only when
  `N * (3 - token_bytes) > interpreter_bytes + dispatch_table_bytes` (typically
  >25–40 repeated call sequences for a 40–90 B interpreter) and vector
  ownership is free on **all** targets (never 48K ROM-owned `RST` slots).

### Compact ordered state-machine rows (`arch`, `REQUIERE BUILD`)

Candidate when repeated state/condition/action branches dominate. One row is
`state, condition, action, next`; if **every** ID fits 0..15, encode it as
`(state << 4) | condition, (action << 4) | next` (two bytes). Validate IDs and
handler existence before packing; never truncate an out-of-range ID to fit.

- Preserve ordered first-match semantics: test rows in order for the current
  state, execute only the first true condition, and put that state's unconditional
  default last. Preserve action/transition order and any handler-visible state.
- Bound the scan by row count or end pointer, not an assumed matching default.
  Define missing-transition and invalid-state/handler behavior explicitly (for
  example, unchanged state/no action or the existing error path); malformed
  tables must not scan or dispatch outside their bounds.
- Count engine + handlers + condition/action vectors + tables + alignment in
  final maps; report peak stack/RAM separately. Compare against the existing
  direct branches and a dense dispatch table. A sparse packed table may save
  storage while adding a worst-case linear scan; measure the last-match/no-match
  path against the frame/interrupt budget.
- Reject if IDs overflow, side effects change order, the engine is not amortized,
  or worst-case timing fails. Validate all state/event pairs against the original,
  overlapping conditions/default priority, missing transitions and invalid IDs;
  then build and run the actual target implementation before claiming a win.

Pattern attribution: [The Automata](https://www.oddbit-retro.org/z80-masterclass-the-automata/).
Use the row/engine idea only; it implies no calling convention or stack-scratch
permission. The [executable example](../tests/test_technique_examples.py) checks
host FSM equivalence, priority and error boundaries; it proves neither target
runtime behavior nor Z80 size/timing.

## I. Memory lifetime and overlay of buffers

- Union lifetimes: screen during load, unpack window, music buffer, level
  scratch — one region, many phases (extends self-destructing init).
- Printer buffer / UDG / sysvar gaps as temporary tables only with ownership
  proof and esxDOS safety.
- Stack as scratch for leaf decode (with DI if needed) vs BSS permanence.

## J. Sound engines (size lens)

- Beeper engines vs AY players: data format dominates; strip unused effects
  channels and multi-song drivers when product uses one track.
- Do not pull a full tracker runtime for three hard-coded SFX; specialize.

## K. 256B / 4K intro techniques that transfer to games

- Generate geometry/text from tiny seeds instead of storing frames.
- Reuse ROM character set + few custom UDGs.
- Palette/attr cycling instead of unique bitmaps.
- One generic "plot column/span" instead of many sprite sizes — only when
  current art fits the restriction.
- These are often `AGGRESSIVE` for product code; keep after SAFE arch/data wins.

## L. C / SDCC / z88dk size levers (beyond c-patterns.md)

- `__z88dk_callee` vs caller cleanup: measure **all** callsites.
- `__naked` + hand ASM for leaves that SDCC ruins with IX frame.
- Section attributes and `-pragma-redirect` to drop unused stdio pieces.
- `--max-allocs-per-node` and `--opt-code-size` can change helper selection —
  re-preflight after flag changes; do not mix flag experiments with code edits
  in one candidate.
- `sizeof("lit")` materialization trap (see c-patterns.md).

## M. Anti-patterns (size folklore)

- Replacing working `ldir` with clever SP loops for **bytes** without DI/SP
  proof (often larger after safety glue).
- Shipping both a general clipper and per-sprite special cases "temporarily".
- Keeping debug `printf` paths compiled into release maps.
- Counting decoder-less "RLE" that still needs a unique unpacker per asset.
- Using undocumented opcodes on a support matrix that includes strict
  emulators or non-Z80N cores without opt-in.

## N. Coverage checklist (black-belt / full scan add-on)

When `scan` or `blackbelt` runs, state `found` / `none` / `n/a` for:

- resident vs banked split
- CRT/startup/.dot ceiling
- IM2/vector page cost
- display next-line / attr strategy
- Z80N conditional wins (if Next in matrix)
- compression net chain
- generative/mirrored/packed tables
- buffer lifetime overlays
- sound driver specialization
- SDCC callsite-wide convention math

Silence on these after a broad scan usually means the pass was shallow.

## External research cross-link

For codec choice, IM2/ROM, display/banking, decoder consolidation, or obscure
toolchain behavior, follow the bounded discovery and transfer rules in
`external-research.md`.
