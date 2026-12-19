---
name: shrink-z80
description: Evidence-first binary-size optimization for Z80 and ZX Spectrum projects, including mixed ASM/C built with z88dk or SDCC. Use to reduce linked code, data, BSS, stack pressure, resident payloads, banks, overlays, library pulls, generated code, and compressed assets. Uses the shared workflow skill to scale execution while ranking only locally evidenced net savings.
---

# Shrink Z80

Handle `help`, `version` and `changelog` here before loading workflow or
inspecting the target project. Analysis is read-only.

## Runtime Portability

- Canonicalize the discovered `SKILL.md` path by following symlinks and Windows
  junctions, then resolve `SKILL_DIR` from its physical parent.
- Use the Python 3 interpreter exposed by the host or explicitly provided by
  the user; never assume a Windows, macOS, or Linux path.
- Invoke bundled scripts and `../../scripts/run_in_worktree.py` by verified
  canonical absolute path so project-local same-named scripts cannot masquerade
  as skill evidence.

## Modes

- `help`: summarize modes from this file and stop.
- `version` / `changelog`: run `<python> "$SKILL_DIR/../../scripts/bundle_info.py" --version` or `--changelog` (supports `--limit N` / `--all`), report its output, and stop.
- `preflight`: profile artifacts and pressure targets, then stop.
- `scan` (default) ranks net savings on the pressure target. For a linked
  scan use the user's per-candidate threshold or 30 B net. A total goal may
  require several smaller wins. Group below-threshold leads in one tail line.
- Focused modes include `deadcode`, `dedup`, `micro`, `data`, `compress`,
  `refactor`, `arch`, `libpull`, `blackbelt` and `reserve`.
- In `compress`, compare the current loader and original ZX0 with the
  [bundled TramaZX PC compressor and Z80 readers](../../tools/tramazx/README.md)
  when forward decoding fits. Follow the net accounting in the dispatcher.
- `diverge` requests broad coverage with the same proof gates.
- `agent` invokes `tools/shrink-agent/shrink_agent.py` only on an explicit
  request to apply savings or run the agent. Follow the census, decision and
  dry-run gates in `references/dispatcher.md` before launch.

## Workflow Core

For project work, apply `$workflow` at `../workflow/SKILL.md`. A workflow route never
widens the read-only contract. If the sibling skill is unavailable, report the
limitation and work directly. Read `references/hard-contract.md` first.

1. Establish the pressure target (storage, CODE/DATA, resident RAM, BSS/stack
   gap, bank/overlay ceiling or reserve) and the evidence required.
2. For `scan` or `micro` on one known routine with source-only claims, inspect
   that boundary and the matching section of `references/asm-micro.md` or
   `references/c-patterns.md`. Apply `references/z80-byte-evidence.md`. Skip
   global inventory, freshness, census and project reporting references.
   Honor any explicit minimum. Return the local estimate, preserved contracts,
   risks and the check needed. Label unverified linked effects `REQUIERE BUILD`
   and stop.
3. Otherwise follow `references/dispatcher.md` for the selected mode. Use
   `references/preflight.md` for a requested or missing baseline. Stop after
   the profile in `preflight` mode. For linked scans the main agent runs the
   census once per target, then follows `references/high-impact.md` and
   any `[auto_triggers]`. Only the main agent can confirm net savings.
4. Load `references/agent-orchestration.md` only for independent winner
   families that add value. Pass their briefs to `$workflow`.

## Domain Demand

Classify after preflight and pass the result to `$workflow` when it is in
`auto`:

- **Focused**: one file/routine/asset/category and a known pressure target.
  A light route is normally sufficient.
- **Standard**: multiple plausible size mechanisms or uncertain linked impact.
  A medium route can isolate the highest-value uncertainty.
- **Deep**: an explicit broad/exhaustive request, or several independent
  high-risk size mechanisms whose evidence cannot be resolved in one stream. A
  heavy route can investigate independent high-yield lanes.

An explicit workflow level wins. Missing agents reduce parallelism, not byte
accounting or safety. A default `scan` begins with the highest-payload evidenced
lane; it is not a full-project promise. Expand only while another lane can
materially change the result. An explicitly broad, exhaustive, or `diverge`
pass must cover every applicable high-yield lane, or state that the pass is
incomplete.

## Discovery and reporting

Start with SAFE wins in the requested scope. Stop when they meet the goal and
coverage. If they fall short or none reach the threshold, automatically inspect
relevant sections of `references/size-playbook-extended.md`,
`references/size-blackbook.md` and `references/asm-micro.md` read-only.
Use `references/external-research.md` only on a dispatcher research trigger.

Explain gain, risk and verification in plain language. Require explicit opt-in
before applying any AGGRESSIVE, DANGEROUS, EXPERIMENTAL or undocumented idea.

## Core Rules

- Preserve behavior unless the user explicitly accepts more risk.
- Rank by net bytes on the pressure target; below the threshold, list only.
- Moving resident code that only one overlay or bank uses into it is a
  resident saving. Moving overlay code into resident is never a saving.
- Rank larger SAFE wins before AGGRESSIVE or EXPERIMENTAL ideas.
- Never sum dependent, subsumed, mutually exclusive, or unbuilt candidates.
- Exact artifact claims require the freshness gate; stale or unbound artifacts
  remain `REQUIERE BUILD`.
- Compression claims use net storage and separate peak-RAM accounting.
- When only micro wins survive a broad scan, state which larger wins were checked.
