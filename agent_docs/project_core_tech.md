# Project Core Technology

## Tools

- Most helpers use the Python standard library (3.9+ target, minimum unverified).
  Full TOML parsing needs 3.11+ or a safe fallback. [Skill validation](../scripts/validate_skills.py)
  uses [PyYAML](../scripts/requirements-validation.txt). Tests use pytest.
- [shrink-agent](../tools/shrink-agent/README.md) needs Python 3.11+ and loads
  the Anthropic SDK only for live API calls.
- Leave BridgeZX planning, transfers, wire protocol and IP storage to the
  official Python 3.10+ client.
- [TramaZX](../tools/tramazx/README.md#build-and-verify) builds with GCC and
  C++17. The Windows executable is standalone. Reader tests use SjASMPlus,
  Python 3.11 and the `z80` package. The optional 293-block benchmark needs
  trusted NetChess ZX sources and original ZX0 build outputs at `5ec7c0e6`.

## Boundaries

- Analysis keeps the primary tree read-only. Explicit mutation gates permit
  `develop-z80`, authorized `port-spectranext` consumer slices, requested
  `debug-z80` repairs after causal proof or approved `organize-z80 apply` slices.
  `document-z80` checks source claims and edits only requested public docs.
- Run skill builds, measurements, probes and experimental repairs in detached
  disposable worktrees via [the shared runner](../scripts/run_in_worktree.py).
  Explicitly launched shrink-agent uses its own disposable branch worktree.
  It requires all-target builds, size gates, configured tests and model review
  before accepting commits. It never merges or pushes automatically.
- [Train TramaZX dictionaries](../skills/shrink-z80/references/size-playbook-extended.md#comparing-tramazx-with-zx0)
  on the PC. Use `--dict old.dict --train-max` to try a smaller prefix.
  Keep the prefix mapped through `DE-1` and repack all dependent blocks if
  it changes. Use the 69-byte Compact reader only if every block passes
  `--compact N --short` with the same marker. Verify RAM and bank savings
  against the linked image and map.
- BridgeZX authorization covers only named sources, the selected Spectrum,
  optional destination and requested sequence. Never retry an uncertain transfer.
- Stale or source-unmatched artifacts cannot support `PROVEN`, `EXACTO` or
  equivalent promoted claims. Model review alone is not proof.
- Preserve ABI/register/flag/stack contracts, interrupts, paging/banks, overlays,
  memory placement, firmware/ports, contention, target ceilings and generated code.
