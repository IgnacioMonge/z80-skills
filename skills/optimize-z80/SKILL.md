---
name: optimize-z80
description: Read-only strategy engine for optimizing Z80 and ZX Spectrum projects across size, speed, RAM, rendering, latency, banking, overlays, data layout, C-to-ASM, z88dk/SDCC codegen, ABI, toolchain, and model-specific hardware constraints. Uses the shared workflow skill to scale execution, then ranks only project-local, policy-compliant candidates with explicit validation.
disable-model-invocation: true
---

# Optimize Z80

For `version` or `changelog`, resolve `SKILL_DIR` from the physical parent of
`SKILL.md`, following symlinks and Windows junctions. Run the verified
`<python> "$SKILL_DIR/../../scripts/bundle_info.py" --version` or `--changelog`
with the requested `--limit N` or `--all`. Report its output and stop before
loading workflow or inspecting a project.

## Workflow Core

For analysis, apply `$workflow` at `../workflow/SKILL.md`. A workflow route never
widens the read-only or experiment permissions. If the sibling skill is
unavailable, report the limitation and work directly.

Read `references/hard-contract.md` before any analysis command or promotion.
It owns canonical paths, disposable worktrees, cleanup and contamination checks.
Use the host or user-specified Python 3 interpreter and verified absolute paths.
`"$SKILL_DIR/scripts/preflight.py"` is the sole preflight entry point.

## Modes

- **Triage** (default): inspect current source/artifacts read-only; no build;
  stale artifacts cap confidence.
- **Measurement**: use a disposable worktree for a reproducible baseline build
  when real byte/cycle/latency deltas matter.
- **Experiment**: requires explicit user approval; apply and measure one
  candidate in a disposable worktree, then remove it unless the user explicitly
  asks to retain it.

Use `shrink-z80` when bytes are the sole metric and `audit-z80` for correctness.

## Domain Demand

Classify after preflight and pass the result to `$workflow` when it is in
`auto`:

- **Focused**: one zone, bottleneck, file, or candidate. A light route is
  normally sufficient.
- **Standard**: multiple plausible mechanisms or a material uncertainty. A
  medium route can isolate the highest-value uncertainty.
- **Deep**: broad project, several active zones/targets, conflicting evidence,
  high-risk timing/banking/ABI work, or an explicit exhaustive request. A heavy
  route can investigate independent high-value lanes.

An explicit workflow level wins. Missing agents reduce parallelism, not
evidence or policy gates. A normal triage stops when new lanes cannot change
the ranking; an explicit exhaustive request covers all applicable lanes or
reports the limitation.

## Evidence and references

1. Run preflight once for the current inputs. Inspect target, policy, dirty
   state, toolchain, build recipe, source mix and artifact freshness. Read
   `references/project-policy.md` when a policy exists or constraints need inference.
   Verify target hints against the active recipe before ranking. A declared
   target takes precedence, especially in multi-target trees.
2. Identify the dominant bottleneck in a compact zone map. Read the matching
   sections of `references/optimization-paths.md` and `references/profiles-and-zones.md`.
   Use `references/multiagent-roles.md` only for useful independent lanes.
   Pass their briefs to `$workflow`.
3. Treat `recommended_references` as leads. Load only material matching the
   observed zone from the table below. Use `references/terminal-blockers.md`
   for command constraints and `references/measurement.md` for measurement.
4. Escalate read-only when SAFE candidates fall short. Examine relevant deeper
   techniques without waiting for the user to name them. Explain gain, risk
   and verification for `undocumented`, `smc`, `sp_abuse`, `interrupt_windows`
   or `rom_dependency` candidates in plain language and require explicit opt-in.
5. Reject forbidden lanes and wrong-target candidates before scoring. Merge
   duplicates, rank globally and check finalists against `references/risk-matrix.md`,
   `references/z80-proof-obligations.md` and `references/traps.md`.

| Signal | Reference |
| --- | --- |
| General Z80 or deeper instruction choices | `references/z80-techniques.md` |
| Next, `+zxn` or Z80N | `references/z80n-next.md` and, for DMA, Copper or sprites, `references/next-dma-copper-sprites.md` |
| Spectrum model, hardware or modern I/O | `references/zx-spectrum-models.md`, `references/zx-spectrum-hardware.md` or `references/modern-spectrum-io.md` |
| C lowering or ABI | `references/c-to-asm.md` or `references/z88dk-sdcc-abi.md` |
| Loops, traversal or math | `references/loops-and-data.md`, `references/arithmetic.md` or `references/demoscene-math.md` |
| Rendering or collision | `references/generated-rendering.md` or `references/simulation-and-collision.md` |
| Decoding, audio buffers or sync data | `references/asset-representation.md`, `references/audio-and-frame-queues.md` or `references/timeline-assets.md` |
| Toolchain experiment | `references/toolchain.md` |
| Research trigger, catalogue gap or requested examples | `references/external-research.md`, `references/technique-coverage.md` or `references/usage-examples.md`, respectively |

## Helpers

Use the resolved paths for `pattern_scan.py`, `asm_callgraph.py`, `map_hotspots.py`,
`contention_audit.py`, `tstate_estimate.py`, `bincompare.py`, and
`score_candidates.py` only for the matching signal. Scanner and static
timing/map estimates are candidate evidence, never `PROVEN` by themselves.
When ASM comments claim exact cycle costs, run `tstate_estimate.py
--audit-annotations`; a mismatch or unknown blocks promotion, while a match
still remains static candidate evidence until the relevant runtime gate passes.
Python 3.11+ is required whenever a TOML policy must be parsed or enforced;
`score_candidates.py --policy` rejects older runtimes, enforces
`constraints.maintainability = "release"` vetoes and `[targets.<name>]`
ceiling/stack-floor gates, and supports `--profile auto` to derive scoring
weights from `priority`. On Python 3.9–3.10, run only policy-free paths or pass
explicitly verified `--target` and `--forbidden` overrides, enforce any
remaining constraints before scoring, and report that the TOML policy was not
parsed.

## Candidate Contract

Each candidate states:

- current anchor and evidence freshness;
- bottleneck/zone and mechanism;
- expected size, cycles/latency, RAM/stack, and UX effect as applicable;
- risk, target applicability, forbidden-lane tags, rollback, and validation;
- confidence: `PROVEN`, `LIKELY`, or `SPECULATIVE`;
- why it outranks alternatives now.

External sources and subagents generate candidates only. `PROVEN` requires
current local evidence or a reproducible measurement.

## Output

- policy, target, profile, and artifact freshness;
- compact zone/coverage ledger;
- ranked candidates and rejected policy/target tricks;
- at most three next experiments;
- validation/measurement plan;
- short process traps only when they affected the result.

## Hard Rules

- Measure at most one candidate with the required approval. Clean the disposable
  worktree and verify that the primary tree stayed unchanged.
- Multi-target candidates pass only when every declared target meets its own
  limits from a fresh artifact built from the same frozen source revision and
  configuration baseline.
- DI/EI, SP abuse, SMC, undocumented opcodes, floating bus, and hardware timing
  require explicit risk tags and target-specific validation.
- One failed command must change the next method.
