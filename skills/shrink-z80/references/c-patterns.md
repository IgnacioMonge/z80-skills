# C-Generated Size Patterns

Use this file for C-heavy shrink work and any `libpull` pass.

## High-yield patterns

- `*`, `/`, and `%` can drag library helpers into the binary
- integer promotions widen work to 16-bit and can make trivial expressions expensive
- `switch` can be smaller as a cascade or as a table depending on case count
- boolean branches that only materialize `0`/`1`/`255` can sometimes become `sbc a,a`, `adc a,0`, or flag-derived masks
- struct indexing and wide array indexing can multiply or materialize offsets
- `const` data belongs in `CODE`, not duplicated in writable sections
- manual boolean masks are usually smaller than C bitfields under SDCC

## SDCC ABI, Frame, and z88dk CRT Levers

Apply these global/function-level levers before micro-editing ASM:

- **`__preserves_regs(...)` (SDCC)**: declare untouched registers on stable ASM
  or leaf callees (for example, `void f(void) __preserves_regs(d, e);`).
  Deletes caller `push/pop` spills across *every* callsite.
  *Failure mode / check*: silent caller corruption if the callee later writes a
  declared register; audit the callee listing on every edit.
- **`--callee-saves fn1,fn2` / `#pragma callee_saves` (SDCC)**: shifts
  register preservation from callers into the callee. Apply the *net across
  callsites* rule: helps functions with many callers, loses bytes on 1–2
  callsites.
- **`static` local variables vs `IX` stack frames (+ `--fomit-frame-pointer`)**:
  moving non-reentrant leaf locals to `static` replaces `IX` frame setup and
  `DD`-prefixed `(ix+d)` traffic with direct absolute addressing.
  *Veto / trade-off*: permanently consumes BSS RAM and **forbids** recursion,
  re-entrancy, or ISR callers. Verify call graph and measure net `CODE + BSS`.
- **z88dk `zpragma.inc` CRT/clib pruning**: on `z88dk` builds without an
  intentional custom CRT, inspect `.map` for stdio/heap pull and check:
  `CLIB_OPT_PRINTF` (enable only used format specifiers),
  `CLIB_MALLOC_HEAP_SIZE = 0`, `CLIB_STDIO_HEAP_SIZE = 0`,
  `CLIB_EXIT_STACK_SIZE = 0`, and `CRT_ENABLE_RESTART = 0`.
  *Failure mode / check*: breaks return-to-BASIC/host or hidden `malloc` /
  `atexit` dependencies in third-party libraries; run full boot and exit tests.
- **Anti-pattern — C23 `_BitInt(N)`**: avoid `_BitInt` widths other than 8 or
  16 on Z80; non-native widths force SDCC to emit masking/emulation helpers
  that bloat both code size and stack traffic.

## Source-level rewrite themes

- replace multiply or divide by powers of two with shifts or masks
- replace small constant multiplies with add or shift sequences when safe
- keep counters and indexes 8-bit when the real range allows it
- avoid one-callsite wrappers that only rename an existing library call
- review string formatting or parsing code for heavy stdio drag
- replace repeated switch bodies with token tables or function-less dispatch when table bytes amortize
- pack pointer tables into byte offsets when all targets share a page or base
- hoist invariant `strlen` or table lookups out of loops in input/render/update paths
- split rare paths from hot paths so common code avoids wide arithmetic and helper calls

## Archive-member extraction granularity (`REQUIERE BUILD`)

When a map shows one referenced library routine bringing unrelated routines
with it, check the linker's extraction unit. If it extracts whole object
members, build independent routines/helpers as separate archive members; splitting
functions inside one object does not change that unit. Do not assume section
garbage collection, or that a smaller `.lib` means a smaller program.

- Preserve public symbols, shared data ownership, ABI, initialization and
  registration roots, and library/link order. A routine with no ordinary caller
  may still be required by startup, callbacks or a registration table.
- Compare unchanged minimal-consumer and all-feature-consumer builds before and
  after, using production flags. Inspect final maps for extracted members,
  retained roots and duplicate data; compare final binaries and run both consumers.
- Accept only a net saving in the pressured memory region without breaking the
  full consumer. Reject when existing section elimination already removes the
  excess, shared dependencies pull it back, or glue/alignment cancels the saving.

Pattern attribution: [libgpx optimization research](https://github.com/retro-vault/libgpx/blob/main/docs/research/OPTIMIZATION-2026-09.md).
Its measurements are not transferable to another build.

The [executable example](../tests/test_technique_examples.py) compares linked
maps/binaries for minimal and all-feature consumers with z88dk-z80asm when
available. It checks extraction and emitted bytes, not consumer runtime behavior.

## Codegen traps proven in the field

- `sizeof("literal")` materializes the string literal in the target binary
  under SDCC even when only the size is used; compute lengths with a macro
  constant or host-side assert instead.
- Calling-convention changes are net wins only across ALL callsites:
  `__z88dk_fastcall`/`__sdcccall(1)` shrink the callee but SDCC often fattens
  every callsite; with ~11 callsites a promised local saving collapsed to a
  net 5 bytes in a measured case. Count callee delta minus the sum of callsite
  deltas from the linked map, never the callee alone.
- Generic dispatch layers (event/action reducers, pointer-fed plumbing,
  capability structs) multiply SDCC push/pop and field reloads; a portable
  session core that cost ~0 on GCC hosts cost +31 KiB resident on Z80. Any
  block destined for a size-constrained target must be assembled and linked
  with production flags in the same phase it is written — qualitative review
  of generated ASM cannot detect physical impossibility.

## Verification

- check the `.map` before claiming a libpull saving
- if a single source-level operator is the only trigger, say that explicitly
- if the saving depends on dead code elimination or helper removal, label it `REQUIERE BUILD`
- inspect generated `.asm` before trusting that SDCC found the obvious 8-bit or strength-reduction form
- inspect generated `.asm` before adding manual peepholes; SDCC version and `--sdcccall` can already have done the intended rewrite
