# Dispatcher

Obey `hard-contract.md`. Use the local exception in `SKILL.md` for eligible
source-only passes. Never infer that a missing census is empty.

## Baseline

- Use `preflight_scan.py` for a requested inventory or when target selection,
  build flags or artifacts are unclear. In `preflight` mode report the profile,
  pressure targets and `[auto_triggers]`, then stop.
- Before exact artifact claims, run `artifact_freshness.py` or reuse an
  equivalent current gate. Stale or unbound artifacts support triage only.
- For linked `scan`, `diverge`, `reserve` and `agent`, run the census once per
  target before category scanners. Include each overlay or bank linked against
  that map. Repeat `--overlay` for each binary and omit it for flat builds.
  Pass the per-candidate threshold in bytes, independent of the total goal.
  `<python> "$SKILL_DIR/scripts/winner_census.py" --map <map> --bin <CODE.bin>
  --origin <load-address> --min-bytes <threshold> [--overlay <NAME>=<binary>]`
  If inputs are missing, continue available source analysis, flag the gap and
  mark linked claims `REQUIERE BUILD`.

## Targeted scripts

- `map_summary.py`: selected map, sections, stack gap, resident/banked and
  startup hints.
- `libpull_scan.py` and `generated_helper_scan.py`: linked/generated helper
  roots.
- `deadcode_scan.py`: reachability candidates.
- `literal_dup_scan.py`: source literals, tables, and possible encodings.
- `z80_pattern_scan.py`: hand/generated ASM candidates.
- `net_compression_check.py`: storage and peak-RAM arithmetic from measured
  integers.

Never select among multiple maps by mtime alone. Scanner output is a candidate
queue, not confirmed savings.

## Mode Routing

- `scan` follows `high-impact.md` in census order. Use only scanners selected
  by the census, `[auto_triggers]` or a material gap in the current evidence.
- `diverge` covers every applicable high-yield lane. Use `agent-orchestration.md`
  only where independent lanes add value.
- `deadcode`: deadcode scanner + `high-impact.md`; verify indirect calls,
  exports, map presence, and shared tails.
- `dedup`: literal/repeated-sequence scanners; separate source duplicates from
  generated echoes.
- `micro`: `asm-micro.md`, `z80-byte-evidence.md`, pattern scanner.
- For `data` / `compress`, use the literal scan, `high-impact.md` and current
  asset measurements. Follow [compression and asset pipelines](size-playbook-extended.md#f-compression-and-asset-pipelines-net-accounting)
  for ZX0 and TramaZX. Use `external-research.md` only when the trigger fires.
- `arch` / `refactor`: `high-impact.md` plus `arch-data` and any
  evidence-selected companion lane.
- `libpull`: `c-patterns.md`, map, generated code, and libpull scanners.
- `blackbelt`: SAFE pass first, then targeted sections of
  `size-blackbook.md`, `size-playbook-extended.md`, and
  `external-research.md`.
- `reserve`: use the scan order, SAFE candidates first, and stop when every
  declared target reaches the requested reserve (default 128 bytes only when
  the user gives no target).
- `agent` requires a completed census. If any family reaches the threshold,
  report its net bytes and ask the user to choose structural wins or the
  agent's routine-level edits. Only after they select the agent or the census
  yields no qualifying family, run `preflight`. If `<project>/shrink-agent.toml`
  is missing, use `$SKILL_DIR/../../tools/shrink-agent/examples/template.toml`
  and `$SKILL_DIR/../../tools/shrink-agent/README.md` to create it.
  Choose `size_symbol` by the pressure target. Set `python` if the build
  needs the host interpreter. Add a `files`
  target for overlays or banks linked apart from the main map (`maps` too when
  their link writes maps, so their routines are proposed), put the project's
  size/layout checks in `tests`, and list only targets the project's
  instructions allow to build. Run
  `<venv-python> "$SKILL_DIR/../../tools/shrink-agent/shrink_agent.py" --config <that file> --dry-run`
  with `<venv-python>` = `~/.z80-skills/venv/bin/python` (Windows:
  `~/.z80-skills/venv/Scripts/python.exe`; if missing or `~/.z80-skills/.env` is
  absent, run `$SKILL_DIR/../../tools/shrink-agent/install.py` first). Gate: at least one
  candidate, `.c` routines listed as `c`, and every `excerpt` line `ok`;
  otherwise fix the config and stop. Then launch the same command without
  `--dry-run` in the background (defaults: 5 routines, 2 USD; pass
  `--iterations` or `--max-usd` only when requested) and report from
  `~/.z80-skills/shrink-runs/<project>-<timestamp>/shrink.log`. No lanes.

After the baseline, follow the selected mode and the SAFE stall rule in
`SKILL.md`. For broad work, cover every applicable high-yield lane, grouping
irrelevant ones in one `n/a` note.

## Evidence

- `EXACTO`: counted from current source/listing or measured on a fresh build.
- `ESTIMADO`: local formula is defensible but linked impact may change.
- `REQUIERE BUILD`: linker elimination, layout, branch range, packed output, or
  multi-target acceptance still needs measurement.

Verify flags, registers, stack, ABI, timing, linker cascades, decoder/setup
cost, workspace lifetime, and all declared target ceilings as applicable.

## Research Trigger

Read `external-research.md` when:

- the user requests deep/forum/demoscene/repository mining;
- a codec, toolchain rule, generated pattern, or target-specific technique can
  change a top result;
- the SAFE pass stalls below the requested goal;
- local sources disagree or an exact external implementation/test is needed.

Research output remains speculative until local byte and behavior proof exists.

## Output

Apply `blind-spots.md` and `reporting.md`. Rank independent net wins first, then dependencies and
build-required candidates. Keep rejected traps only when they explain why an
apparently strong idea failed.
