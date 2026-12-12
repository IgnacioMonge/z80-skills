---
name: audit-z80
description: Evidence-first, read-only review of mixed Z80 ASM/C projects, especially ZX Spectrum code built with z88dk or SDCC. Use for preventive or broad bug audits, for the correctness risk of a change set (diff, branch, or PR) without an observed failure, involving ABI, stack/register/flag clobbers, ISR/shared state, memory maps, banks/overlays, firmware, generated code, toolchain behavior, hardware timing, or regression risk, or for an expert craft review of whether an expert Z80/SDCC programmer would accept the code or find it inflated, hollow, duplicated, or non-idiomatic, including vibecoded or AI-generated code. Do not use for root-cause diagnosis of one observed failure. Uses the shared workflow skill to scale execution while preserving Z80-specific evidence and safety gates.
disable-model-invocation: true
---

# Audit Z80

Handle `help`, `version` and `changelog` from this file before loading
workflow or inspecting the target project. All audits are read-only.

## Runtime Portability

- Canonicalize the discovered `SKILL.md` path by following symlinks and Windows
  junctions, then resolve `SKILL_DIR` from its physical parent.
- Use the Python 3 interpreter exposed by the host or explicitly provided by
  the user (written `<python>` in references); never assume a platform-specific
  path.
- Invoke bundled scripts as `"$SKILL_DIR/scripts/<name>.py"` and
  `"$SKILL_DIR/../../scripts/run_in_worktree.py"` by verified canonical
  absolute path, never as a project-relative `scripts/<name>.py`.

## Modes

- `help`: summarize modes from this file and stop.
- `version` / `changelog`: run `<python> "$SKILL_DIR/../../scripts/bundle_info.py" --version` or `--changelog` (supports `--limit N` / `--all`), report its output, and stop.
- `preflight`: run the relevant profile scripts, report escalation signals, and
  stop.
- `auto` (default): preflight, then choose focused, standard, or deep demand;
  end with a craft pass.
- `full` / `diverge` cover every applicable category and the complete craft
  review at the depth supported by the evidence.
- `diff [<base>..<head>]`: audit the correctness risk a change set introduces
  or exposes; without a range, review the branch and uncommitted changes
  against the default branch's merge base.
- `craft [<paths>]` / `craft diff [<base>..<head>]`: expert craft review of
  the code as it stands, or of what a change set adds: inflated, hollow,
  duplicated, or non-idiomatic ASM/C, with measured deltas and a verdict.
- Focused modes: `asm`, `c`, `abi`, `isr`, `memory`, `spectrum-hw`, `esxdos`,
  `toolchain`, `copt`, `map`.

## Workflow Core

For audits, apply `$workflow` at `../workflow/SKILL.md`. A workflow route never
widens the read-only contract. If the sibling skill is unavailable, report the
limitation and work directly. Hand one observed failure with unresolved
causality to `$debug-z80`.

1. Read `references/hard-contract.md`. Build one profile and evidence digest
   with `references/preflight.md`. In `preflight` mode report it and stop.
2. Follow `references/dispatcher.md` for the selected mode. Load only checks
   relevant to the scope and its proof boundaries. Use `references/change-review.md`
   for `diff` and the range in `craft diff`.
3. Use `references/craft-review.md` for `craft` and the craft pass in `auto`,
   `full` or `diverge`. Reuse the profile. Skip that pass when the user requests
   correctness only.
4. Load `references/agent-orchestration.md` only for independent lanes that add
   value. Pass their briefs to `$workflow`. Load `references/external-research.md`
   only on a dispatcher research trigger.

## Domain Demand

Classify after preflight and pass the result to `$workflow` when it is in
`auto`:

- **Focused**: explicit files/functions, one boundary, and a concrete question.
  A light route is normally sufficient.
- **Standard**: two or more interacting domains, a fuzzy symptom, or a material
  evidence gap. A medium route can isolate the highest-value uncertainty.
- **Deep**: broad/full scope, high-impact corruption or timing risk, mixed
  source/generated evidence, several targets, contradictory artifacts, or an
  explicit exhaustive request. A heavy route can investigate independent lanes.

An explicit workflow level wins. Missing agents reduce parallelism, not evidence
standards. In `auto`, stop after risk-prioritized lanes cease changing the
result. In explicit `full`, cover every applicable lane or state that the audit
is incomplete.

## Promotion and reporting

Scripts, agents, prior knowledge and web sources supply leads. The main agent
applies `references/promotion-gate.md` to current source or fresh artifacts.
Verify reachability, ABI, stack, flags, registers, interrupt state, memory
layout, generated code and target constraints as applicable.

Use `references/reporting.md`. Put findings before profile and coverage. If
none survive, say so and identify the strongest residual risk.
