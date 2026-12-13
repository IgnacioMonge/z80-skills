# shrink-agent

**Languages:** **English** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

[← Back to Z80 Skills README](../../README.md)

Unattended, evidence-gated binary-size reduction for z88dk projects, driven by
an LLM provider (Anthropic or OpenAI-compatible endpoints). It is the applying
counterpart of the read-only `shrink-z80` skill: the skill finds and ranks
savings; this tool tries them one routine at a time and keeps only edits that
survive every configured gate.

## How a run works

1. Creates a disposable git worktree of the project on a new branch
   `shrink/auto-<timestamp>`. The primary checkout is never touched.
2. Builds every configured target and records the linked size of each
   (`size_symbol - origin` from the map, or file sizes for overlays/banks).
3. Ranks editable routines by size from the first target's map (`code_compiler`
   and `code_user`, plus mapped overlay `.map` files when configured).
4. For up to `--iterations` routines (default `5`; checks `--max-usd`, default
   `2`, before every generation request):
   - The configured proposer model (`proposer_model`, Anthropic or
     OpenAI-compatible) receives the routine source, compiled output (`z88dk-dis`
     when `binary` is configured), project rules, and `shrink-z80` /
     `optimize-z80` guidance, then returns one exact search/replace edit or
     declines.
   - Applies the edit and rebuilds **all** targets.
   - Evaluates gates in order: every target builds; total size falls and no
     target grows; configured `tests` pass; optional deterministic
     `[[verify.ticks]]` baseline-vs-candidate vectors match in `z88dk-ticks`; an
     independent review call (`reviewer_model`) returns `EQUIVALENT`.
   - On pass: creates one commit per routine recording per-target byte deltas
     and `HW PENDING`. On fail: resets the worktree and feeds failure details
     back for up to `max_rounds` repair rounds.
5. Removes the worktree when done. The branch keeps accepted commits (or is
   deleted if empty). Nothing is pushed or merged automatically.

The model reviewer is a heuristic filter, not formal proof. One commit per
routine keeps any hardware regression trivial to bisect and revert.

Edits resolve their real destination before writing. Links escaping the
worktree, aliases to non-editable files and files with multiple hard links are
rejected without applying the batch.

The budget uses configured prices. Before every proposal, review, repair or
nudge it reserves the input estimate plus 10% and 1024 tokens of headroom at the
highest applicable input rate, and the maximum output cost. Anthropic requests
use the provider's input-token count; OpenAI-compatible requests use the UTF-8
size of the serialized request as an upper bound. If the remaining budget
cannot cover the reservation, the run stops and discards the pending candidate.
Generation requests have no automatic retries; an uncertain API response stops
the run. Token counts and configured prices are estimates, so this is not a
provider-enforced billing cap. Keep prices current and use provider spending
controls when a strict billing limit is required. See
[token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting).

## Setup

### Anthropic (default `agent.provider = "anthropic"`)

- Run `python3 tools/shrink-agent/install.py` (Python 3.11+ required for the
  tool venv; pass `--python PATH` if needed). It creates `~/.z80-skills/venv`,
  prompts for `ANTHROPIC_API_KEY` (and optional `ANTHROPIC_WORKSPACE_ID`),
  writes `~/.z80-skills/.env` outside any repository, and verifies the key.

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # optional
  ```

### OpenAI-compatible providers (`"openai"` / `"openai-compatible"`)

Set `[agent]` in your project TOML config to target OpenAI, Gemini OpenAI
endpoints, DeepSeek, Grok, or local Ollama / LM Studio servers using only Python's
standard library (`agent.base_url`, `agent.api_key_env`):

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

Store the named key (for example `OPENAI_API_KEY=...`) in `~/.z80-skills/.env`.
Localhost `base_url` endpoints run without requiring an API key.

- Ensure `z88dk` (`zcc`, `z88dk-z80asm`, `z88dk-dis`) and your project's build
  tools are on `PATH` (plus `sjasmplus` and `z88dk-ticks` if enabling
  `[[verify.ticks]]`).

## Use

From any supported host inside a z88dk project, invoke `shrink-z80 agent` (it
runs `winner_census.py` first, reports structural winners, and asks before
launching `shrink-agent`). Manually from a shell:

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# Baseline sizes and candidate list; no API calls, no branch kept.
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# Real run with defaults: 5 routines, stop before spending $2.
& $py shrink_agent.py --config examples/bitstream.toml

# Longer run.
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# Specific routines only.
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

Every run writes logs under `~/.z80-skills/shrink-runs/<project>-<timestamp>/`:

- `shrink.log`: one line per routine (outcome, bytes, cost, running totals).
- `events.jsonl`: complete proposals, reviews, and gate outputs.

Outcomes: `ACCEPT`, `DECLINE`, `BADEDIT`, `NOBUILD`, `NOGAIN`, `TESTFAIL`,
`TICKS-DIFF`, `REVIEW-DIFFERENT`, `REVIEW-UNSURE`, `SKIP`, `ERROR`.

Inspect accepted commits after a run and verify on real hardware before merging:

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### Supervising from your coding agent

Let your agent launch `shrink-agent` in the background and check `shrink.log`
periodically instead of streaming verbose logs. The tool already stops on budget
exhaustion, `max_consecutive_failures`, or when candidates are exhausted; stop
early if repeated `NOBUILD` errors indicate a broken environment.

## Configuration

See [`examples/template.toml`](examples/template.toml) and
[`examples/bitstream.toml`](examples/bitstream.toml). Key fields:

| Field | Meaning |
|---|---|
| `project.root` | Read-only primary checkout (defaults to the directory containing the config). |
| `project.editable` | Globs the proposer may edit; keep timing-critical drivers excluded. |
| `project.python` | Interpreter substituted for `{python}` if project builds need extra packages. |
| `project.rules`, `project.toolchain` | Build and constraint facts passed to proposer and reviewer models. |
| `project.path_map` | Map location prefix rewrites for generated copies (e.g. `{ "build/generated/" = "" }`). |
| `project.tests` | Extra commands run after size gain, before model review (`{python}` expands to active Python). |
| `[[targets]]` | Measured units (`build`, `map`, `size_symbol`, `origin`, optional `binary`). Empty `build` reuses the prior target build. `files = "build/*.OVL"` gates overlay/bank files individually; optional `maps` proposes their routines. |
| `agent.provider` | `"anthropic"` (default), `"openai"`, or `"openai-compatible"`. |
| `agent.base_url` | Endpoint base URL for OpenAI-compatible providers (e.g. `http://localhost:11434/v1`). |
| `agent.api_key_env` | Env var name loaded from `--env` (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY` defaults; optional for localhost). |
| `agent.*_model` | Model IDs for proposer and reviewer; override pricing via `[prices]` (`model = [in, out, cache_w, cache_r]`). |
| `[[verify.ticks]]` | Optional deterministic ASM leaf verification comparing baseline vs candidate on `sjasmplus` + `z88dk-ticks` (`routine`, `vectors`, `check_regs`, `flag_mask`, `max_cycles`, `harness_org`). |
| `agent.max_rounds` | Proposal + repair rounds per routine. |
| `agent.max_attempts_per_routine` | Maximum visits per routine in one run. |

## Limits

- Routine boundaries come from linker maps (inline data and local labels up to
  the next symbol count toward that routine); inspect `--dry-run` on non-sccz80
  toolchains first.
- Routines longer than 400 lines are skipped.
- `[[verify.ticks]]` targets self-contained pure ASM leaf routines; model review
  is not proof of behavioral or hardware equivalence.
- Targets build sequentially; end-to-end runtime scales with project build time.

## Tests

```powershell
& $py -m pytest -q tools/shrink-agent
```

The test suite uses fake projects, scripted agents, and optional live-skipped
assembler/emulator probes when tools are absent.
