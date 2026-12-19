# Project Structure

| Path | Ownership |
| --- | --- |
| `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json` | Host manifests. Keep versions aligned. |
| `skills/<name>/` | `SKILL.md`, `agents/openai.yaml`, references, safety rules, analyzers and tests. |
| [workflow](../skills/workflow/SKILL.md) | Canonical execution policy. |
| [scan_common.py](../skills/shrink-z80/scripts/scan_common.py) | Audit and shrink share traversal, matching, reporting helpers and map/symbol parsing. Rules and reports stay separate. |
| [tools/tramazx/](../tools/tramazx/README.md) | TramaZX encoder (`tramazx.cpp`, `zx0.hpp`), trainers (`train.hpp`, `refine.hpp`), ASM readers (`z80/`) and tests (`tests/`). |
| [shrink-agent](../tools/shrink-agent/README.md) | Optional optimizer with its own worktree controller and tests. |
| `scripts/` | Installers, validation, worktree runner, behavior evaluations and regression tests. |
| `evals/` | Routing, evidence and policy suites, fixtures and schemas. Raw traces and results go in ignored `results/`, verified summaries in `baseline.json`. |
| `pytest.ini` | Test collection and local import paths. |
| `agent_docs/` | On-demand context governed by [AGENTS.md](../AGENTS.md). |

The [README](../README.md) covers installation, usage, skills and validation.
Keep the `port-spectranext` build pipeline in the external cartridge checkout.
