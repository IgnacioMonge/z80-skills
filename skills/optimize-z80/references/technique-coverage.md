# Technique Coverage

Read for a catalogue audit or when the observed bottleneck has no useful
candidate in the normal route. This is a maintained coverage map, not a claim
to enumerate every Z80 optimization or a checklist to load on each invocation.

**Developed** means the linked guidance gives a mechanism, applicability,
cost/tradeoff and validation/rejection boundary. **Mentioned** means discovery
or selection guidance exists but no operational treatment of that subfamily.
**Absent** means no dedicated treatment beyond this ledger. Documentation
coverage never means a technique is proven faster in the current project.

## Core CPU And Representation

| Family / subfamily | Coverage | Canonical entry / remaining limit |
| --- | --- | --- |
| Split 16-bit loop counters | Developed | [Loops](loops-and-data.md#split-16-bit-loop-counters); zero/65536 and register ownership |
| Biased single-pair counter and CPI loop control | Developed | [Biased counter](loops-and-data.md#biased-single-pair-counter), [CPI](loops-and-data.md#cpi-as-pointer-advance-and-bc-test); 1..65281 guard, CPI flags and contention |
| Partial LDI unroll and remainder entry | Developed | [Copies](loops-and-data.md#partial-unrolling-and-remainder-entry); entry cost and overlap |
| JR/JP choice and flag reuse | Developed | [Branches](loops-and-data.md#branch-choice-and-flag-lifetime); probability versus deadline |
| A-preserving classifiers with Z results | Developed | [Predicate contracts](z80-techniques.md#a-preserving-predicates-with-z-results); ASM callers, clobbers and exhaustive input checks |
| Hoisting, loop unswitching and fusion | Developed | [Loop transforms](loops-and-data.md#hoisting-specialization-and-fusion); aliasing/ISR boundaries |
| Pointer induction, page walks, sentinels | Developed | [Traversal](loops-and-data.md#pointer-induction-and-termination); bounds and final pointer |
| Split word tables and field arrays | Developed | [Layout](loops-and-data.md#split-tables-and-field-arrays); padding and other consumers |
| Packed flags, narrow IDs, power-of-two indexing | Developed | [Representation](loops-and-data.md#packed-flags-and-narrow-indices); extra accesses and ownership |
| Constant and distribution-specific arithmetic | Developed | [Arithmetic](arithmetic.md); range, intermediate width and worst case |
| Iterative division by 2^N-1 and 2^N+1 | Developed | [Iterative division](arithmetic.md#iterative-division-near-powers-of-two); exact preload/pass count per width, no remainder, 16-bit speed crossover |
| Signed saturating narrowing | Developed | [Narrowing](arithmetic.md#signed-narrowing-with-saturation); clamp semantics and Z exactness contract only |
| Galois LFSR steps | Developed | [LFSR](demoscene-math.md#galois-lfsr-steps); period only, adjacent correlation, zero state |
| External square-root, modulo-3, /3 and decimal kernels | Mentioned | [Corpora review](z80-routine-corpora-review.md#verified-kernels); checked at pinned revisions, per-file terms and local proof still required |
| Incremental stepping and fixed point | Developed | [Incremental math](arithmetic.md#incremental-coordinates-and-error-accumulators); rounding and drift |
| Small-domain, nibble and symmetry tables | Developed | [Lookup tradeoffs](arithmetic.md#small-domain-and-decomposed-lookup-tables); decomposition proof |
| SMC, shadow registers, stack fill, indirect dispatch | Developed | [Core techniques](z80-techniques.md); existing policy/ABI gates |
| Index halves, SLL, IN F,(C), DDCB/FDCB copy-to-reg, OUT zero, R sampling | Developed | [CPU-specific techniques](z80-techniques.md#undocumented-registers-as-loop-machinery) and [IN F,(C) / DDCB](z80-techniques.md#in-fc-and-ddcbfdcb-copy-to-register); pinned CPU and live flags |
| RLD/RRD non-BCD nibble operations | Developed | [Nibble rotation](z80-techniques.md#rld-and-rrd-non-bcd-nibble-operations); writable `(HL)` and 18 T cost |
| 1-bit SMC opcode toggling and EX (SP),HL coroutines/inline args | Mentioned | [SMC opcode toggle](z80-techniques.md#smc-immediates-and-jr-offsets) and [size-blackbook](../../shrink-z80/references/size-blackbook.md#3-demo-grade-flagregister-idioms); RAM-only/DI and tail-call/callgraph limits |
| ROM constants, overlapping code, self-destructing init | Mentioned | [Size families](z80-techniques.md#size-dark-art-families-condensed-index); individual implementations remain project-specific |
| DAA conversion tricks and packed-string decoders | Mentioned | Same size-family index; no exhaustive flags/decoder treatment |

## Rendering, Hardware And System Costs

| Family / subfamily | Coverage | Canonical entry / remaining limit |
| --- | --- | --- |
| Uncontended placement, frame windows, I/refresh | Developed | [Model timing](zx-spectrum-models.md); actual model/bank/phase still required |
| Vertical bitmap stepping | Developed | [DOWN_HL](zx-spectrum-hardware.md#down_hl-across-character-rows-and-thirds); reference check, not a universal ASM routine |
| Preshifted sprites and shared shift tables | Developed | [Sprite phases](zx-spectrum-hardware.md#preshifted-sprites-or-shared-shift-tables); spill/mask/storage costs |
| Transparent/opaque spans and compiled sprites | Developed | [Specialization](zx-spectrum-hardware.md#transparent-opaque-and-mixed-spans); generator and clipping costs |
| Dirty redraw, restoration and incremental scrolling | Developed | [Redraw](zx-spectrum-hardware.md#incremental-redraw-and-scrolling); overlap and dense-change fallback |
| Screen-page history and safe flipping | Developed | [Page-local history](zx-spectrum-hardware.md#page-local-history-and-screen-flipping); complete frames, paging ownership and target timing |
| Floating-bus acquisition | Developed | [Floating bus](zx-spectrum-hardware.md#floating-bus); model-specific marker/cadence still needs implementation |
| Compression selection and decoder/workspace accounting | Developed | [Measurement](measurement.md#compression-tradeoff-evidence-card), [representation/inverse/stream state](asset-representation.md) and [load path](optimization-paths.md#load-time); individual codec kernels not catalogued |
| UART/filesystem batching and state reuse | Mentioned | [I/O](modern-spectrum-io.md); no device-specific FIFO budgets or driver recipes |
| Frame slicing and perceived latency | Developed | [Temporal amortization](z80-techniques.md#temporal-amortization-work-spread-across-frames) and [UX](optimization-paths.md#perceived-latency-ux) |
| ABI/codegen and linked runtime/initialization | Developed | [ABI](z88dk-sdcc-abi.md), [CRT/sections](toolchain.md#linked-runtime-and-initialization); installed compiler decides |
| Banking and overlays | Mentioned | [Banking path](optimization-paths.md#overlay--banking), [128K map](zx-spectrum-hardware.md#128k--paging) and [visibility transactions](generated-rendering.md#paging-must-preserve-simultaneous-visibility); no per-engine layout |
| AY/beeper kernel optimization | Mentioned | [Audio signals](zx-spectrum-models.md#audio-and-input); player-specific kernels absent |
| Exact quarter-square, signed correction, difference tables and BCD | Developed | [Demoscene math](demoscene-math.md); host identities do not validate emitted kernels or speed |
| Generated sampling kernels, affine derivation and executable work lists | Developed | [Generated rendering](generated-rendering.md); generation/residency/dispatch costs and target proof still required |
| Fixed-tick simulation, pool lifecycle and collision contracts | Developed | [Simulation/collision](simulation-and-collision.md); no complete engine or swept solver supplied |
| AY resource arbitration, write events and ready-frame queues | Developed | [Audio/queues](audio-and-frame-queues.md); chip backend and real presentation service remain project-specific |
| Generated event timelines and parameter tracks | Developed | [Timeline assets](timeline-assets.md); source format, timebase and exporter correctness must be verified |
| Full line/polygon rasterizers and swept-collision implementations | Absent | Bounds/contact contracts are covered; complete clipping/fill/continuous collision engines are not |
| Z80N extended opcodes (Next CPU size/speed surface) | Developed | [Z80N Next reference](z80n-next.md); Next-only builds or `#ifdef` isolation, `PUSH nn` big-endian pitfall |
| Next DMA/Copper/hardware-sprite recipes | Mentioned | [Next DMA, Copper and sprites](next-dma-copper-sprites.md): programming contracts, cost model and traps from one book source; no driver, and target peripheral evidence still required |
| MSX/CPC/other peripheral acceleration recipes | Absent | Core Z80 techniques apply; VDP/CRTC/device recipes are outside current references |

## Research And Evidence

The operational additions concentrate on three questions, checked against
primary material on 2026-09-11:

| Question | Source class / anchor | Transfer and verification |
| --- | --- | --- |
| Can repeated loop control/math work be removed? | [Grauw's loops](https://map.grauw.nl/articles/fast_loops.php) and [multiplication](https://map.grauw.nl/articles/mult_div_shifts.php), author implementations for MSX; [Zilog manual](https://www.zilog.com/docs/z80/um0080.pdf), CPU specification | Mechanisms supported externally; nominal loop formulas derived separately and checked by the bundled example tests. No imported MSX timing percentages. |
| Can layout, phases and byte classes remove rendering work? | [SP1 example](https://www.z88dk.org/wiki/doku.php?id=libnew:examples:sp1_ex1), engine-author documentation for Spectrum | Phase-table precedent; generic storage/compositor formulas are local derivations with reference checks, not SP1 performance claims. |
| Can linked runtime/data costs disappear? | [z88dk guidance](https://github.com/z88dk/z88dk/wiki/WritingOptimalCode), toolchain-maintainer documentation | Supported mechanisms; installed CRT, map and boot validation still decide applicability. No project savings measured. |

Keep absent/mentioned entries honest. Expand them when an actual target or
requested catalogue scope supplies the implementation and validation boundary;
do not copy a manual or add an instruction merely because it exists. A broad
project review should also consider deleting work or changing the algorithm
before selecting assembly mechanisms. Follow [external research](external-research.md)
when the next material gap can affect the decision.

The [Antique Toy review](antique-toy-review.md)
(2026-10-19, pinned revision) covers 23 English chapters, 16 appendices and
companion tools. Its six optional references develop the additional families
above while excluding incorrect snippets and unsupported timing/optimality
claims. They do not add optimized audio kernels, Next DMA recipes or a complete
game/raster engine.

The [routine-corpora review](z80-routine-corpora-review.md)
(2026-10-22, pinned revisions) covers Zeda's and baze's collections and their
linked pages. It adds the loop, division, narrowing and LFSR entries above
with original examples and bundled tests, records two contract errors in the
source articles, and lists externally written kernels checked over their
full domain. It adds no CRC, floating-point or TI-specific recipe.
