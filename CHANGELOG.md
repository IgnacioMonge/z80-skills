# Changelog

## [Unreleased]

### Changed

- `route-z80` distinguishes a size regression investigation from byte recovery.
  `port-spectranext` now separates local testing of an integrated target from
  hardware acceptance and handoff.
- `debug-z80` explains how to isolate a known-good historical revision.
  `document-z80` checks incoming links after page or heading changes.
  Workflow host adapters use the same model selection rules.
- TramaZX Compact now takes 72 bytes, 71 with marker 255 and 62 with marker 2
  in short mode. That last reader leaves AF' alone. Existing streams still
  work with the same marker.
- `compact.inc` needs B = 0, as in a Classic reader, and always clears carry.
  The full version used to leave it set. A custom reader that shifts carry in
  needs `SCF` after the include.
- TramaZX parses uniform blocks in linear time. Dictionary training skips
  unused entries and zero updates, and Max uses a smaller rotation table
  when its counts fit in 32 bits.
- The project notes now map TramaZX sources, test dependencies and reader
  constraints. The release and verification guides link to the canonical
  commands and keep historical results separate from current checks.

### Fixed

- `send-bridgezx` rejects blank sources and machine selectors before probing.
  Listing devices cannot remove one. A suggested IP needs user confirmation.
- `audit-z80` respects the selected numeric base for assignments in symbol
  files. A stack gap from plain numbers needs `--sym-base`. `shrink-z80`
  tracks includes across uncertain C conditions when checking artifact
  freshness.
- The C scans of `audit-z80` and `shrink-z80` evaluate continued `#if` and
  `#elif` conditions as one line. A condition such as `#if 0 || NEXT` no
  longer hides a possible dependency.
- `optimize-z80` rejects invalid proof references and flags wrong branch
  costs, unsupported jumps and ambiguous multi-instruction timing comments.
- `develop-z80` and `organize-z80` keep milestones and migrations open while
  required checks are pending. `organize-z80` reports outdated maps in the
  handoff unless the user authorized a map update.
- TramaZX includes expansion in the reported overlap margin so even a
  growing stream fits at or above the destination address.
- Best and Max retry a smaller prefix when short-reader distances may be
  too long. Rejections identify the sample and the failed limit. Max can
  use a manual seed without shared four-byte sequences and resume after
  a rejected batch. Invalid output directories fail before training.
- TramaZX no longer takes a misplaced option as a file name, which used to
  write a file called `-f`. It removes the truncated output after a failed
  write and reports a missing file as such.
- The short Compact reader accepts an expression such as `16+1` as marker.
- The TramaZX guides explain how to use two Compact readers in one program
  and which readers need interrupt handlers to save AF'. The last dictionary
  example no longer writes to a file that already exists.
- `audit-z80` reviews a host-only or vendored folder in `craft_scan.py` when
  the caller names it. A target without source to review and a `--context`
  that is not a folder are now errors with exit code 2. A checkout named
  `release` or `build` no longer hides its source. Directory scans skip
  build and distribution folders at any depth below the project root.
  A file with two paths counts once. `z80_pattern_scan.py` reports skipped
  host-only files.
- The scanners of `audit-z80` and `shrink-z80` warn about files skipped for
  their size or a read error.
- `optimize-z80` scans a single file with `pattern_scan.py` and a single ASM
  or listing file with `asm_callgraph.py`, which rejects C files. A missing
  path is an error in `pattern_scan.py`, which recognizes preprocessed C
  files (`.i`) and no longer hangs on prototypes with long attribute names.
- `audit-z80` and `shrink-z80` print the note that belongs to each pattern hit.
  `deadcode_scan.py` lists call targets in a stable order and applies the
  200-entry limit only to defined symbols.

## [0.11.1] - 2026-12-19

### Added

- [TramaZX](tools/tramazx/README.md) adds `--train-max` for a slower PC
  search over shared dictionary contents and copy distances. Pass a previous
  dictionary with `--dict` to try smaller budgets. The trainer keeps the
  lowest measured total including the prefix. The Z80 readers are unchanged.
- `shrink-z80` and the guides explain how to reuse a dictionary. The
  293-block NetChess comparison now covers Compact 14. On 240 images,
  reducing the prefix from 768 to 556 bytes saved two more bytes of packed
  data with the same 69-byte reader.

### Changed

- During 0.x, fixes, optimizations and improvements to existing tools use
  patch releases. Minor releases introduce new modules or major features.

## [0.11.0] - 2026-12-19

### Added

- [TramaZX](tools/tramazx/README.md) adds `--train-best` on the PC. It
  compares packed samples plus the shared dictionary within a byte limit.
  With `--short`, all samples must fit the 69-byte Compact reader. Existing
  Z80 readers, streams and the fast `--train` command remain compatible.
- `shrink-z80` and the English and Spanish guides explain how to reduce the
  dictionary budget. The optional 293-block benchmark compares storage,
  overlap margins and emulated decode time for 240 images with each prefix.

## [0.10.0] - 2026-12-19

### Added

- [TramaZX](tools/tramazx/README.md) compresses on the PC for ZX0 Classic,
  ZX0 v2 or Compact on the Z80. It reports overlap margins, trains shared
  dictionaries and checks streams for the 69-byte Compact reader with
  `--short`. The general Compact reader takes 73 bytes. `shrink-z80` and
  `optimize-z80` detect the tool and guide comparisons with original ZX0.
  English and Spanish guides include tested ASM examples, a 293-block
  NetChess benchmark and a separate check of 240 dictionary-backed images.
- A read-only `debug-z80` evaluation compares two Spectrum TAP images with
  identical machine code and grades the diagnosis against their load addresses
  and observed return values.
- `optimize-z80` documents the Z80N barrel shifts (`BSLA`/`BSRA`/`BSRL`/`BSRF`/
  `BRLC DE,B`) and `LDDX`/`LDDRX`, plus a flag and timing divergence section.
  It also adds ZX Spectrum Next clock, core 3.02/3.03 and contention timing
  rules.
- `audit-z80` adds ZX Spectrum Next hazard checks: the NextReg selection race,
  hardware IM2 exits, the stackless NMI, `$7FFD` against the MMU, Layer 2 write
  mapping, soft-reset residue, SPI/UART/DMA bus limits and audio headroom.
- `optimize-z80` adds `references/next-dma-copper-sprites.md`. It covers the
  ZX Spectrum Next DMA programming contract, the copy-cost model against
  `LDIR`, prescaler and bus ownership, the core 3.03 blitter, Copper list rules,
  and sprite line budgets. The technique-coverage row moves from Absent to
  Mentioned.

### Changed

- `audit-z80` and `shrink-z80` read each preflight text file at most once.
  `optimize-z80` inventories sources and artifacts in one directory walk.
  Shrink freshness checks reuse generated-source markers within each run.
- The three analysis skills load fewer instructions for routine requests.
  `shrink-z80` separates local byte estimates from linked scans, passes the
  per-candidate threshold to the census and explains how to verify repeated
  code sequences.
- `shrink-agent` reserves the worst-case cost of every proposal, review, repair
  and nudge before sending it: Anthropic requests use the provider's input-token
  count and OpenAI-compatible requests use the UTF-8 size of the serialized
  request. The run stops cleanly when the remaining budget cannot cover the
  reservation, and `--max-usd` must be finite and greater than zero.
- `shrink-agent` no longer retries generation requests automatically. An
  uncertain API response from either provider stops the run instead of
  skipping to the next routine.
- Behavior evals detect the enabled `z80-skills` installation in any
  marketplace through the JSON plugin catalog, verify that marketplace's cached
  copy and accept `--plugin z80-skills@marketplace` when several are enabled.
- Claude Code can invoke the nine specialists without the user typing their
  slash command. The Codex policy is unchanged.

### Fixed

- The bundle changelog command shows the latest release when `Unreleased`
  has no entries after a publication.
- Audit and shrink scanners find sources and maps inside explicitly selected
  worktrees while skipping excluded directories below the requested root.
- `optimize-z80` checks build recipes for target flags, excludes generated
  assembly under `tmp` from source hints and prioritizes Next signals over
  shared Spectrum hardware or TAP files. Explicit project policy still wins.
- `shrink-z80` follows dependencies of explicitly included generated assembly
  and no longer treats a project under `tmp` or `build` as generated output.
- Skill validation rejects blank names, descriptions and instructions, and
  malformed closing frontmatter delimiters.
- The `optimize-z80` Z80N reference now gives the `JP (C)` target as
  `(PC & $C000) + (in << 6)`; the old formula used `(in & $3F) << 8`. It also
  no longer claims that `ADD rr,A` keeps a usable carry, and it adds the
  `LDPIRX` pattern-alignment and `PIXELDN` row-191 traps.
- `shrink-agent` rejects unsupported register selections and comparisons that
  observe zero bits before starting a ticks run.
- `shrink-z80` follows sources declared by named build inputs such as
  `zproject.lst` when checking whether a linked artifact is current.
- `audit-z80` and `shrink-z80` now agree on the stack gap for a top of
  `$0000` and report the BASIC `$FFFF` stack sentinel as unverified.
- `optimize-z80` counts colon-separated instructions after `EX AF,AF'`
  in its static T-state estimate.
- `shrink-agent` rejects edits whose resolved path is not editable, files with
  several hard links, and files whose resolved path changes before writing.
- `shrink-agent` tests compare Windows interpreter paths by file identity,
  including equivalent 8.3 paths.

## [0.9.0] - 2026-12-04

### Added

- Revamped public documentation across 7 languages (`README.md`,
  `README.{es,fr,de,ru,zh-CN,ja}.md` and
  `tools/shrink-agent/README.{es,fr,de,ru,zh-CN,ja}.md`), adding architecture
  overview, host parity notes, and automated link/parity checks
  (`scripts/test_docs_parity.py`).
- `version` and `changelog` utility options in `route-z80`, `shrink-z80`,
  `optimize-z80`, and `audit-z80`, backed by `scripts/bundle_info.py`
  (`--version`, `--changelog`, `--limit`, `--all`, `--sections`, `--commits`,
  `--json`).
- `scripts/install-for-gemini.ps1` installer for Gemini / Antigravity registering
  the checkout in `~/.gemini/config/plugins.json` (unlinking skipped Windows
  junctions under `plugins/`, with optional `-ReplaceCopy`).
- General ASM repeated-sequence outlining (`[outline_candidates]`) in
  `skills/shrink-z80/scripts/winner_census.py` using post-link binary
  suffix/instruction matching across linked routines.
- Multi-provider LLM support (`OpenAICompatible` stdlib client for OpenAI,
  Gemini, DeepSeek, Grok, and local OpenAI-compatible servers) plus optional
  deterministic `z88dk-ticks` equivalence verification
  (`tools/shrink-agent/verify_ticks.py`, `[verify_ticks]` config) in
  `tools/shrink-agent`.
- Automatic 3-level discovery in `shrink-z80` and `optimize-z80`: preflight
  `[auto_triggers]` and `recommended_references`, automatic read-only stall
  escalation from SAFE to deeper lanes, and plain-language opt-in reporting for
  risky/aggressive techniques.
- Expanded Z80/ZX Spectrum references: `skills/optimize-z80/references/z80n-next.md`
  (Z80N / ZX Spectrum Next), SDCC/z88dk ABI/pragma/code-size levers
  (`--max-allocs-per-node`, `--opt-code-size`, `--allow-unsafe-read`,
  `--fomit-frame-pointer`, `#pragma output CRT_ORG_*`, `clib=sdcc_iy`), modern
  packers (ZX0/Salvador, ZX1, ZX2, Exomizer 3, UPKR, Shrinkler), and ASM
  micro/code-size patterns backed by `z88dk-ticks` tests.
- `send-bridgezx` named machines (`--device`, `--devices`, `--forget`) stored
  in the official BridgeZX configuration and identified by the MAC of their
  Wi-Fi module, so an IP changed by DHCP is corrected instead of reused for
  another machine. Without a selection it fails and lists them rather than
  sending to the last IP used by any client; a different answering machine
  stops with exit code `5` before any data is sent, and a silent IP reports
  where the machine's MAC now appears without probing it.
- Existing Spectrum hardware, model, rendering and toolchain references add
  128K bank aliases, paging-latch/read hazards, interrupt transaction details
  and banked loader/CRT contracts. Research guidance adds a pinned, limited
  Tuerkas128/Perseus source assessment.
- `shrink-z80` ASM micro patterns add `cp 0` to `or a` and `ld de/bc,1..3`
  plus `add hl,rr` to `inc hl`, each with the flags and registers that must be
  dead, checked on z88dk-ticks.
- `optimize-z80` toolchain notes give MDL's Spectrum-safe options (`-cpu z80`
  or `z80n`, source dialect, `-po-ldo`, protection pragmas), warn that `-asm`
  expands includes and that `-so` random checks are not proof, and point to its
  pinned pattern catalog with per-rewrite constraints.
- `audit-z80` `craft` mode answers whether an expert Z80/SDCC programmer would
  accept the code or find it inflated, hollow, duplicated, or non-idiomatic;
  `craft diff` judges only what a change set adds. `scripts/craft_scan.py`
  queues structural C and ASM leads (forwarders, single-use helpers, constant
  or unused parameters, clone families across files and overlays, untouched
  register saves, codegen outliers from a fresh map, narrating and history
  comments) with churn-weighted hotspots, counting references across the whole
  project and both arms of `#if`/`#else` and ASM `IF` blocks. Dead code,
  duplicated literals and ASM micro idioms stay with `shrink-z80`'s scanners.
  `references/craft-review.md` requires an expert alternative, a measured delta
  and a preservation argument per finding, adds a blind-rewrite lane that never
  sees the original body, and ends in an evidence-based verdict. `auto` and
  `full` end with a craft pass reported in its own section.
- Reviewed Zeda and baze routine corpora add biased single-pair and CPI loop
  control, iterative division near powers of two, signed saturating narrowing
  and Galois LFSR steps, with original examples, emulator tests and a source
  assessment of checked kernels, contract errors and reuse terms.
- Reviewed Antique Toy references cover math tables, generated rendering,
  simulation, asset representation, audio queues and timeline data, with a
  source assessment and explicit limits on executable and hardware evidence.
- Compact ordered FSM rows, archive-member extraction granularity,
  A-preserving predicates with Z results, and page-local screen history, with
  applicability conditions, fallbacks and executable examples.
- `shrink-z80` winner pass: `scripts/winner_census.py` ranks resident code used
  by a single overlay (with the helpers that move with it), unreferenced
  routines, caller-side stack cleanup per callee and repeated SDCC frame or
  boolean idioms from a linked map and its overlay binaries. `scan` now works
  six winner families (overlay moves, gate-dominated re-checks, allocation
  budget sweep, peephole helpers, callee/fastcall ABI, twin routines) above a
  30 B materiality threshold; micro lanes run only when named, and `agent`
  runs the census and asks before launching shrink-agent.
- `optimize-z80` scorer enforces `constraints.maintainability = "release"`
  (vetoes `undocumented`, `smc`, `sp_abuse` and `interrupt_windows` tags unless
  `[forbidden]` sets them to `false`) and per-target `resident_ceiling` /
  `stack_gap_floor` gates from `[targets.<name>]` against candidate
  `target_metrics`; a missing or failing target vetoes the candidate, and
  omitting `target_metrics` demotes `PROVEN` to `LIKELY`. `--profile auto`
  derives scoring weights from the policy `priority`.
- Workflow roles map to Gemini / Antigravity `invoke_subagent` types and model
  tiers.
- `tools/shrink-agent`: unattended Claude API loop that applies size reductions to a
  z88dk project in a disposable worktree, one routine per commit, gated by all-target
  builds, byte measurement, optional tests and an independent model review.
- Claude Code host mapping in the workflow roles policy: `Agent` subagent types,
  explicit `opus`/`sonnet` selection, no reasoning-effort parameter, no Astra
  equivalent. Codex tables and defaults are unchanged.
- Claude Code installation notes: per-skill junctions from `~/.claude/skills`
  plus a `~/.claude/scripts` junction so `scripts/run_in_worktree.py` resolves.

- Explicit, assignment-scoped Astra Medium option for causal/high-risk delegation.
  Automatic fallback, inheritance, unverified defaults, and effort upgrades cannot
  enable it.
- Opt-in policy decision cases cover authorization, model selection, selective
  context, and verification reuse without replacing historical evaluation results.
- `audit-z80` `diff` mode reviews the correctness risk of a change set: merge-base
  range by default, one focused check per named Z80 risk, and a `BLOCK` /
  `VERIFY FIRST` / `NO BLOCKER FOUND` verdict. Routing and two routing
  evaluation cases cover the boundary with `debug-z80` and generic `workflow`
  review.

- Portable workflow, Z80 domain routing, eight engineering specialists, and
  guarded BridgeZX delivery, with installation tooling and English/Spanish
  documentation.
- Isolated-worktree tooling and routing/evidence evaluation infrastructure.

### Changed

- Vendor-agnostic workflow roles and policy evals: replaced legacy
  vendor-specific model names (`gpt-6.1-sol`, `gpt-6-astra`) across
  `skills/workflow`, `AGENTS.md`, `README.md`, `README.es.md`, and
  `evals/policy.jsonl` with abstract model tiers (`standard`, `strong`,
  `max-standard`) mapped to per-host adapters.
- English and Spanish READMEs cover every supported host: Codex, Claude Code
  and Grok Build installation and invocation, partial Gemini / Antigravity
  support, per-host delegation models, the optional `shrink-agent` tool, and
  root `pytest` validation, with behavior evals marked Codex-only.
- Agent context is compacted around canonical sources, current Grok/Claude
  installation, actual tooling dependencies and distinct worktree boundaries;
  validation commands, historical evidence and decision rationale are preserved.
- Heavy workflow de-escalates to direct work when preflight or a first worker
  leaves fewer than two independent workstreams, and passes one immutable
  preflight/baseline digest to worker capsules so workers neither repeat
  discovery nor create competing worktrees.
- `shrink-z80` moves the shrink-agent setup, `--dry-run` gate and runbook into
  `references/dispatcher.md`, and resolves the worktree runner from the
  physical skill directory after following symlinks and Windows junctions.
- Workflow delegation adds a closed worker status set, verifier finding triage,
  bounded waits with worker resumption, file-less recovery after context
  compaction, and one-worker batching of same-shape edits. Completion maps every
  acceptance criterion to evidence and lists decisions made on the user's behalf.
- Audit, shrink, and optimize hard contracts treat commit messages, change
  descriptions, and asserting comments as search seeds, not proof. Audit coverage
  states a reason for every skipped area, and audit and shrink instructions use
  the host-selected Python interpreter instead of a hardcoded `python3`.
- The nine routed specialists declare `disable-model-invocation: true` so Claude
  Code exposes only `route-z80` and `workflow` implicitly, mirroring the Codex
  implicit-invocation policy. Hosts without that field ignore it.
- The Grok installer test runs PowerShell with `-ExecutionPolicy Bypass`, so a
  Mark-of-the-Web on the checkout no longer fails it under `RemoteSigned`.
- Workflow delegation uses Sol 6.1 instead of Luna/Sol 5.6, preserving each
  assignment's reasoning effort and the explicit Astra Medium opt-in. Current
  documentation and policy evaluation cases follow the new defaults; historical
  evaluation results retain their recorded models.
- Optimize references quantify copy/fill costs, explain model-specific raster
  windows, screen stepping, refresh/snow and undocumented operations, and
  separate demoscene sizecoding from throughput/timing objectives.
  A coverage map distinguishes developed, mentioned and absent families;
  selectively loaded loop/data and arithmetic references, sprite specialization
  and runtime guidance add cost boundaries and executable example checks.
- Behavior evaluations record runtime traces, token usage, observed actions,
  fixture changes, timeouts, and source fingerprints; requested settings remain
  separate from runtime-confirmed data. Additional unprompted evidence cases
  check that domain safeguards do not depend on hints in the request.
- Router and specialist entrypoints load only relevant instructions, share
  execution and worktree contracts, and preserve domain-specific mutation gates.
- Default size scans begin with the highest-value evidenced lane and expand
  only when useful; explicitly exhaustive scans retain full coverage requirements.
- Workflow uses direct Light/Medium execution and bounded Heavy coordination,
  shared model routing, focused repair loops, and bounded evidence handoffs.
  Verification and repair instructions are condensed, with redundant reminders removed.
- English/Spanish README catalogs link to skill contracts instead of repeating
  them; repository maps and project context no longer duplicate the catalog.
- Audit, shrink, and optimize share the external-research procedure while keeping
  domain triggers and evidence rules; organization reports use common fields.
- Audit analyzers share directive-symbol parsing and call the path helper directly.
- Verification now reuses valid results across phases and trees, executes only
  missing or invalidated checks, inspects aggregate build dependencies, and
  combines compatible validation and delivery builds to avoid duplicate work.
- Grok Build loads the canonical `skills/` trees in place through
  `[skills].paths`. The Grok installer no longer copies or patches skill trees
  into `~/.grok/skills`; it removes those obsolete copies instead.

### Fixed

- The Z80 scanners recognize more table and callback references, resolve
  flattened module names from map locations and exclude host files and
  listings from the optimization source timestamp check.
- `shrink-z80` checks shared build inputs before confirming artifact freshness.
  The optional shrink-agent measures same-named banks in different directories
  separately and rejects growth in any measured bank.
- `optimize-z80` handles whitespace in instruction operands, retains large
  symbol spans within their section and reports added or removed JSON metrics.
- `audit-z80` checks stack state on taken conditional returns and distinguishes
  block I/O counts from block memory operations. Historical comparison worktrees
  can now pin the exact base or head commit while retaining isolation checks.
- BridgeZX requires verified device identity at a remembered registry address or
  a current IP supplied by the user. Spectranext platform repairs now require
  user authorization covering that checkout.
- Codex package 0.8.11 refreshes the installed copy. Behavior evaluations
  verify runtime file contents and include positive, source-bound metric cases
  for audit, shrink and optimize.

- `shrink-z80`, `optimize-z80` and shrink-agent no longer treat `call foo`
  plus `ret` to `jp foo` as unconditionally safe: the rewrite now requires the
  return address on top of the stack and a callee that does not read or
  rewrite it. `optimize-z80`'s `pattern_scan.py` reports the pattern as
  `CHECK` instead of `SAFE`.
- `optimize-z80` allows `add a,a` for `sla a` only when H and P/V are dead.
- Standard `python -m pytest -q` collects same-named test modules without
  collisions; shrink-agent tests handle Windows Python paths with spaces and
  aliases through the existing shell-path helper and executable identity checks.
- Plugin version 0.8.10 refreshes installed copies after the tail-call,
  micro-rewrite and MDL reference changes; a cached 0.8.9 copy lacks them.
- Plugin version 0.8.9 refreshes installed copies after `auto` and `full`
  gained the craft pass; a cached 0.8.8 copy does not run it.
- Plugin version 0.8.8 refreshes installed copies after the `audit-z80`
  `craft` mode was added; a cached 0.8.7 copy does not contain it.
- Plugin version 0.8.7 refreshes installed copies after the routine-corpora
  references were added; a cached 0.8.6 copy does not contain those additions.
- Plugin version 0.8.6 refreshes installed copies after the Antique Toy
  references were added; a cached 0.8.5 copy does not contain those additions.
- Repository-owned skill validation accepts boolean `disable-model-invocation`
  without changing invocation policy and survives skill-creator updates.
  Regression tests and documented dependency setup cover the durable validator.
- Plugin manifests use the same version across Codex, the root package, and
  Gemini, so package consistency checks pass after restoring the 0.8.3 tree.
- Workflow distinguishes explicit user overrides from still-applicable project,
  domain, runtime, and evidence requirements; skill-induced stops identify their
  exact source. Organization maps and shrink scans are now scope-conditional.
- Develop and organize activation descriptions are shorter, with their detailed
  scope and exclusions retained in the skill body.

- Optimize's T-state estimator accounts for IX/IY half-register loads,
  INC/DEC and accumulator arithmetic, recognizes SLL, and reports unsupported
  half-register combinations as unknown instead of assigning fallback costs.
- The T-state estimator times CPL, SCF, CCF, DAA, NEG, RETI, RETN, RLD, RRD,
  IM, RLC/RRC and the Z80N extended instructions, with NEXTREG at 17 T
  (`reg,A`) and 20 T (`reg,value`).
- `map_hotspots.py` folds compiler local labels and string literals into the
  owning function and sizes each section's last symbol from z88dk
  `__<section>_tail` constants.
- `winner_census.py` no longer proposes moving a routine to one overlay when
  another overlay references it through a table word, nor lists
  table-referenced routines as unreferenced. It counts SDCC's 5-byte
  `ld hl,n; add hl,sp; ld sp,hl` caller cleanup, marks single-site ABI
  candidates as fastcall-only, and reports resident net bytes for frame-idiom
  helpers when overlays exist.
- BridgeZX instructions now match the executor's client-resolution precedence
  and reject an invalid supplied root without silently selecting another client.
- Audit reports place findings before profile details outside preflight mode.

[Unreleased]: https://github.com/IgnacioMonge/z80-skills/compare/v0.11.1...main
[0.11.1]: https://github.com/IgnacioMonge/z80-skills/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/IgnacioMonge/z80-skills/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/IgnacioMonge/z80-skills/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/IgnacioMonge/z80-skills/releases/tag/v0.9.0
