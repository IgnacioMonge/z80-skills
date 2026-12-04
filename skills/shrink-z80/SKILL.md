---
name: shrink-z80
description: Evidence-first binary-size optimization for Z80 and ZX Spectrum projects, including mixed ASM/C built with z88dk or SDCC. Use to reduce linked code, data, BSS, stack pressure, resident payloads, banks, overlays, library pulls, generated code, and compressed assets. Uses the shared workflow skill to scale execution while ranking only locally evidenced net savings.
disable-model-invocation: true
---

# Shrink Z80

Use this file as a lean dispatcher. Measure before proposing savings and load
only references selected by current evidence.

## Workflow Core

Apply the sibling `$workflow` skill at `../workflow/SKILL.md` as the execution
control plane. Workflow owns effort, agent topology, dispatch, repair,
verification, and integration; this skill owns size modes, byte evidence,
domain lanes, accounting, ranking, and its read-only contract. A workflow route
never widens that contract. If the sibling skill is unavailable, report the
exact limitation and continue directly without claiming delegated execution.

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
- `scan` (default): the winner pass in `references/high-impact.md`. Each
  kept candidate saves at least the materiality threshold: the user's figure,
  else 30 B net on the pressure target. Smaller ones go in one tail line.
  Automatic 3-level discovery (never require non-ASM users to name expert modes):
  1. **Preflight-triggered**: inspect any `[auto_triggers]` surfaced by
     `preflight_scan.py` (z88dk CRT/clib pragmas, SDCC ABI/frame levers, Z80N
     Next surface, compression/compressibility). Skip global scans for a local,
     source-only single-routine pass.
  2. **Stall escalation**: run SAFE lanes first; if they already satisfy the
     user's goal, stop. If SAFE lanes fall short or yield nothing above the
     threshold, automatically escalate (read-only) to
     `references/size-playbook-extended.md`, `references/size-blackbook.md`,
     and `references/asm-micro.md`.
  3. **Plain-language opt-in**: never apply `AGGRESSIVE`, `DANGEROUS`,
     `EXPERIMENTAL`, or `undocumented` ideas without explaining gain,
     trade-off/risk, and required verification in plain language first.
- Focused: `deadcode`, `dedup`, `micro`, `data`, `compress`, `refactor`,
  `arch`, `libpull`, `blackbelt`, `reserve` (usable directly on request, or
  reached automatically on `[auto_triggers]` / SAFE stall).
- `diverge`: force a broad candidate search but retain normal proof gates.
- `agent`: only on an explicit request to apply savings or to run
  shrink-agent (`tools/shrink-agent/shrink_agent.py`). Because shrink-agent
  makes one local edit per routine (micro savings), run `winner_census.py`
  first. If any winner family reaches the threshold, report those winners and
  their bytes, note that the agent yields tens of bytes per routine, and ask
  whether to apply the structural winners or launch the agent; launch only
  after the user chooses the agent or when the census is empty. Follow the
  `agent` setup, `--dry-run` gate, and execution runbook in
  `references/dispatcher.md`.

For every real pass, read `references/hard-contract.md` and
`references/dispatcher.md`.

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

## First Actions

1. Identify the exact pressure target: storage, linked CODE/DATA, resident
   memory, BSS/stack gap, bank/overlay ceiling, or a per-target reserve.
2. A local, source-only pass (one routine, known source, no linked claims)
   needs no census, inventory or artifact check. Otherwise gate artifacts with
   `artifact_freshness.py` unless an equivalent gate remains valid under
   workflow verification rules. Stale maps make the census triage only.
3. Run the census once per linked target, passing every overlay or bank
   binary linked against that map:
   `<python> "$SKILL_DIR/scripts/winner_census.py" --map <map> --bin <CODE.bin>
   --origin <load address> --overlay <NAME>=<binary> ...`
   It ranks `[overlay_only]`, `[unreferenced]`, `[abi_cleanup]` and
   `[frame_idioms]` above the threshold, plus `[mass]` for where large code
   sits. `<python>` is the host interpreter described above.
4. Work the winner families in `references/high-impact.md` in census order,
   plus any `[auto_triggers]` surfaced by `preflight_scan.py`. Run
   `libpull_scan.py`, `deadcode_scan.py`, or `preflight_scan.py` when the
   census, target scope, or stall escalation points at that category. If SAFE
   lanes fall short of the user's goal, escalate read-only to
   `size-playbook-extended.md`, `size-blackbook.md`, and `asm-micro.md` and
   present trade-offs in plain language.
5. Read `references/agent-orchestration.md` only when independent winner
   families add value, then pass selected briefs to `$workflow`.
6. Read `references/external-research.md` only when a research trigger in
   `references/dispatcher.md` fires.
7. Treat script, subagent, and web output as candidates. Only the main agent
   may confirm net savings.

## Reference Map

- Evidence, worktrees, multi-target gate: `references/hard-contract.md`
- Mode and script routing: `references/dispatcher.md`
- Preflight profile and baseline block: `references/preflight.md`
- Domain lanes for delegated analysis: `references/agent-orchestration.md`
- Winner families and materiality: `references/high-impact.md`
- C codegen/libpull and ASM micro patterns: `references/c-patterns.md`,
  `references/asm-micro.md`
- Rare/high-risk static techniques: `references/size-blackbook.md`,
  `references/size-playbook-extended.md`
- Dynamic forum/blog/repository discovery:
  `references/external-research.md`
- Byte and report rules: `references/z80-byte-evidence.md`,
  `references/reporting.md`
- Guardrails: `references/blind-spots.md`
- Unattended applying loop (`agent` mode): `../../tools/shrink-agent/README.md`.
  It edits a disposable worktree and commits to its own branch; this skill's
  read-only contract still governs analysis passes.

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
- If only micro wins survive, state which higher-yield categories were checked.
