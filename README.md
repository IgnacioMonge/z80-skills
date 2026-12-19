# Z80 Skills

![Version 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![License MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![Hosts](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Languages:** **English** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Agent skills for Z80 projects, especially ZX Spectrum and ZX Spectrum Next
software written in assembly, C, or both with z88dk or SDCC. All four supported
hosts — Codex, Claude Code, Gemini / Antigravity, and Grok Build — run from one
shared checkout.

The bundle (`0.11.1`) packages eleven skills: a portable adaptive `workflow`, a
thin Z80 router, eight engineering specialists, and guarded BridgeZX delivery.
It also includes an optional unattended size-reduction tool,
[`shrink-agent`](tools/shrink-agent/README.md).

## Contents

- [Why Z80 Skills?](#why-z80-skills)
- [Architecture](#architecture)
- [Supported hosts](#supported-hosts)
- [Quick start](#quick-start)
- [Installation](#installation)
- [Which skill do I need?](#which-skill-do-i-need)
- [Usage](#usage)
- [How it works](#how-it-works)
- [Optional: shrink-agent](#optional-shrink-agent)
- [Recommended artifacts](#recommended-artifacts)
- [Safety and limitations](#safety-and-limitations)
- [Repository structure](#repository-structure)
- [Development and validation](#development-and-validation)
- [License](#license)

## Why Z80 Skills?

- **Evidence before folklore:** findings and byte/cycle rankings must be anchored
  in current source and fresh build artifacts (`.map`, `.sym`, `.lst`, binaries),
  keeping proven savings, estimates, and hypotheses strictly separate.
- **Accessible without deep ASM knowledge:** `shrink-z80` and `optimize-z80` run
  3-level automatic discovery — preflight `[auto_triggers]`, automatic read-only
  escalation from SAFE lanes to deeper catalogs on stall, and plain-language
  opt-in prompts before risky techniques — so high-value levers surface without
  requiring users to name expert flags.
- **Host-agnostic delegation:** the standalone `workflow` control plane maps its
  `explorer`, `executor`, and `verifier` roles to abstract capability tiers
  (`standard`, `strong`, `max-standard`) across Codex, Claude Code, Gemini /
  Antigravity, and Grok Build.
- **Read-only by default:** analysis passes never modify your primary working
  tree; builds and experiments run inside isolated git worktrees.

## Architecture

```mermaid
flowchart LR
    U["Natural-language Z80 / ZX request"] --> R["route-z80"]
    R -->|"1 selected specialist"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"ordinary bounded task"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["Fresh .map / .sym / .lst + disposable worktree"]
```

## Supported hosts

Every host reads the same canonical `skills/` trees. Nothing needs to be copied
manually (Codex maintains a versioned local copy on `codex plugin add`).

| Host | Installation | Explicit invocation | Implicit entry points | Status |
|---|---|---|---|---|
| Codex | Personal marketplace plugin | `$route-z80`, `$debug-z80`, … | `route-z80`, `workflow` | Full; behavior evals run here |
| Claude Code | Junctions (Windows) or symlinks (macOS, Linux) | `/route-z80`, `/debug-z80`, … | All eleven skills | Full |
| Grok Build | `[skills].paths` in `~/.grok/config.toml` | Through Grok's skill catalog | Follows Grok's catalog; Codex restriction fields may not apply | Full skill loading |
| Gemini / Antigravity | `~/.gemini/config/plugins.json` via `scripts/install-for-gemini.ps1` | Natural language or catalog | `route-z80`, `workflow` | Full skill loading and delegation mapping |

In every host you can describe the task in natural language and let `route-z80`
pick the specialist. Heavy multi-agent delegation adapts to each host's
subagent primitive and model catalog (see [Adaptive and multi-agent
execution](#adaptive-and-multi-agent-execution)).

## Quick start

1. Clone the repository once under your home directory:

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. Register it with your host (details in [Installation](#installation)):

   | Host | Command |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py` then `codex plugin add z80-skills@personal` |
   | Claude Code, Windows | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code, macOS or Linux | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. Open a **new** task or session. Skill catalogs load at startup and do not
   refresh inside an already open session.

4. Verify installation and test a Z80 request:

   ```text
   route-z80 version
   ```

   ```text
   Use route-z80 to choose the right specialist for this request: the 128K
   build crashes after returning from the ISR.
   ```

## Installation

### Requirements

- One supported host: Codex, Claude Code, Gemini / Antigravity, or Grok Build.
- Git, to clone and update the repository.
- Python 3.9 or later for bundled helpers (`optimize-z80` requires 3.11+ to parse
  TOML project policies; BridgeZX delivery requires 3.10+; `shrink-agent`
  requires 3.11+). On Windows, use `python` or `py` where examples say `python3`.
- PowerShell (`pwsh`) on Windows for the Claude Code, Grok Build, and Gemini /
  Antigravity installers.
- z88dk, SDCC, `sjasmplus`, or `z88dk-ticks` only when your project or local
  measurement/verification needs them. This repository includes no compilers,
  emulators, or profilers.

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` creates or updates
`~/.agents/plugins/marketplace.json`, points the `z80-skills` entry at this
checkout, and preserves all other entries. Codex then installs the plugin with
all eleven skills.

Only `route-z80` and `workflow` are invoked implicitly. The nine specialists
remain available explicitly as `$send-bridgezx`, `$develop-z80`, `$document-z80`,
`$port-spectranext`, `$debug-z80`, `$audit-z80`, `$organize-z80`, `$shrink-z80`,
and `$optimize-z80`. After routing, `route-z80` loads only the selected
specialist so routine work stays on plain `workflow`.

Do not keep duplicate copies, symlinks, or junctions of bundled skills under
`~/.agents/skills/<name>` or `~/.codex/skills/<name>`. They shadow the plugin
and miss package-level scripts such as `scripts/run_in_worktree.py`. Never edit
`~/.codex/plugins/cache` directly.

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

Both installers link `~/.claude/skills/<name>` to `skills/<name>` for all eleven
skills, plus `~/.claude/scripts` and `~/.claude/tools` so `../../scripts/...`
and `../../tools/...` resolve cleanly. They are idempotent: stale links are
replaced while real directories in the way are reported without being deleted.

Claude Code can load any of the eleven skills on its own. You can also invoke
them directly as `/develop-z80`, `/optimize-z80`, and so on.

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

Adds `<repo>/skills` to `[skills].paths` in `~/.grok/config.toml` so Grok Build
reads the skill trees directly. It also removes stale copies of the eleven
skills from `~/.grok/skills` and `~/.claude/skills` while leaving unrelated
personal skills untouched.

If you also use Claude Code on the same machine, pass `-SkipClaudeCleanup`:

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

Registers this checkout in `~/.gemini/config/plugins.json` (preserving existing
entries and `inherits`) so Antigravity discovers all eleven skills live without
copying files. Antigravity's Language Server skips Windows directory junctions
under `~/.gemini/config/plugins`, so the installer unlinks any legacy junction
there (`-ReplaceCopy` also removes a prior static copy). The repository ships
`gemini-extension.json`, and `workflow` maps delegation roles to
`invoke_subagent` on runtimes that expose it (see
[roles](skills/workflow/references/roles.md#host-adapters)).

### Updating

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code, Grok Build, and Gemini / Antigravity read updated repository trees
directly. Codex caches versioned copies, so after pulling a new release bump,
rerun:

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

Open a new task or session in every host to reload updated skill metadata.

## Which skill do I need?

| Skill | Use it when | You get |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Any engineering task, Z80 or not, where effort and delegation should match risk. | Direct Light or Medium execution, or flat Heavy coordination with bounded workers. |
| [route-z80](skills/route-z80/SKILL.md) | Any natural-language Z80 request, even when the match looks obvious; skip only when naming a specialist explicitly. | One selected specialist, or plain `workflow` for ordinary bounded work. |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | Named files or directories should be sent to a ZX or Next over BridgeZX. | Guarded transfer to a MAC-verified machine or the explicit/last-known IP. |
| [develop-z80](skills/develop-z80/SKILL.md) | An explicit product initiative or active SDD dossier (not routine fixes). | Concept brief, spec, plan, backlog, implementation, and verified evidence. |
| [document-z80](skills/document-z80/SKILL.md) | Public documentation needs creation, restructuring, review, or language parity. | Evidence-grounded READMEs and documentation aligned across languages. |
| [port-spectranext](skills/port-spectranext/SKILL.md) | Porting an existing ZX program to the Spectranext cartridge (not Spectrum Next). | Canonical intake, consumer-seam bounds, artifact gates, and hardware handoff. |
| [debug-z80](skills/debug-z80/SKILL.md) | An observed failure has unknown cause, conflicting evidence, or regression. | One falsifiable causal explanation and, on request, one minimal fix. |
| [audit-z80](skills/audit-z80/SKILL.md) | Broad correctness review, change-set risk (`diff`), or craft review (`craft` / `craft diff`). | Read-only findings ranked by severity/confidence, or measured craft deltas and verdict. |
| [organize-z80](skills/organize-z80/SKILL.md) | Module ownership, dependencies, layout, banks, or overlays need mapping or migration. | Proportional map, design, reversible migration slice, or explicit no-change decision. |
| [shrink-z80](skills/shrink-z80/SKILL.md) | Storage, linked size, resident RAM, BSS/stack, banks, or overlays must shrink. | Net reductions ranked by safety and evidence, including outlined ASM sequences. |
| [optimize-z80](skills/optimize-z80/SKILL.md) | Size, speed, RAM, rendering, and latency compete (including ZX Spectrum Next / Z80N). | Up to three prioritized experiments with impact, risk, rollback, and validation. |

### Bundle utility commands (`version` / `changelog`)

`route-z80`, `shrink-z80`, `optimize-z80`, and `audit-z80` expose `version` and
`changelog` modes backed by `scripts/bundle_info.py`. Running `route-z80 version`
or `route-z80 changelog` reports the installed manifest version (`0.11.1`), git
revision (when present), and latest [`CHANGELOG.md`](CHANGELOG.md) entries without
loading specialist references.

## Usage

Describe the target, objective, and available artifacts. Name skills in prose,
as `$name` in Codex, or as `/name` in Claude Code.

### Bundle version and changelog

```text
route-z80 version
```

```text
route-z80 changelog
```

From a shell inside the repository root:

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### Adaptive workflow

```text
Use workflow in auto mode to implement this change with the smallest sufficient
execution level and preserve the repository's existing contracts.
```

### Z80 domain routing

```text
Use route-z80 to choose the single relevant specialist for this Z80 repository
request, or use plain workflow if no specialist evidence contract is needed.
```

### BridgeZX delivery

```text
Use send-bridgezx to send build/game.nex to my Spectrum Next with the last
known BridgeZX IP, under GAMES/DEMO.
```

### Repository documentation

```text
Use document-z80 to restructure this project's README as the landing page,
verify every build and hardware claim, and keep all language files aligned.
```

### Specification-driven development

```text
Use develop-z80 to lead this ZX Spectrum Next game idea from concept to verified
implementation. Choose and run the SDD stages; ask only when a material product
decision is missing.
```

### Spectranext cartridge porting

```text
Use port-spectranext to resume this existing ZX program's port to the
Spectranext cartridge. Begin with the canonical port gate and preserve the
consumer seam.
```

### Root-cause debugging

```text
Use debug-z80 to isolate why this 128K build crashes after returning from the
ISR. Identify the causal owner with one discriminating check before editing.
```

### Auditing

```text
Use audit-z80 in auto mode to review this mixed ASM/C project (prioritize ABI,
ISR, and memory) and end with a craft review pass.
```

```text
Use audit-z80 in diff mode against main to check whether these C/ASM changes
break preserved registers, shared state, or the memory map.
```

```text
Use audit-z80 in craft mode on src/overlay and asm/overlay. Measure waste, show
the expert Z80/SDCC alternative, and give a verdict.
```

### Organization

```text
Use organize-z80 in design mode to map ownership and banking placement, then
propose the smallest justified boundary change.
```

```text
Use organize-z80 in apply mode for this approved slice only; preserve symbol
scopes, maps, ABI, and the rollback point.
```

### Size reduction

```text
Use shrink-z80 in scan mode. Recover at least 512 bytes of CODE/DATA without
changing behavior, separating exact savings from estimates.
```

```text
Use shrink-z80 in compress mode to compare ZX0/Salvador, TramaZX, ZX1, ZX2,
Exomizer 3 and UPKR for net savings and peak RAM during decompression.
```

[TramaZX](tools/tramazx/README.md) compresses on the PC and decodes in Z80
assembly. The guide explains when to keep ZX0, use Compact or share a dictionary.
For a smaller shared dictionary, lower the byte limit with `--train-best`.
For final assets, try the slower `--train-max` search and reuse a previous dictionary with `--dict`.

### Multi-objective optimization

```text
Use optimize-z80 in Triage mode to identify the bottleneck (including Z80N /
Spectrum Next paths if targeted) and return the top three ranked experiments.
```

```text
Use optimize-z80 in Measurement mode to capture a fresh baseline in a disposable
worktree without modifying the main working tree.
```

## How it works

### Local evidence before folklore

- Only current code and fresh, revision-matched artifacts confirm a finding or
  byte/cycle improvement.
- `.map`, `.sym`, `.lst`, generated ASM, and binaries count only when built from
  the same revision, flags, and target.
- Scanners, external research, and worker agents propose candidates; never treat
  them as proof.
- Stale artifacts explicitly cap confidence (`NEEDS BUILD`, `SPECULATIVE`).
- Multi-target changes promote only when every configured target passes its own
  ceilings (`resident_ceiling`, `stack_gap_floor`).

### Automatic discovery and plain-language opt-in

Non-ASM experts should never miss high-value levers merely because they did not
name compiler pragmas or size lanes manually:

1. **Preflight triggers:** `shrink-z80` (`preflight_scan.py` emitting
   `[auto_triggers]`) and `optimize-z80` (`preflight.py` emitting
   `recommended_references`) surface matching z88dk CRT/clib pragmas, SDCC ABI/
   code-size options, Z80N Next hardware paths, and compression targets directly.
2. **Stall escalation:** passes start with `SAFE` lanes; if savings or headroom
   fall short, the skill automatically escalates read-only into extended
   size/micro catalogs (`size-playbook-extended.md`, `size-blackbook.md`,
   `asm-micro.md`, `demoscene-math.md`, `generated-rendering.md`).
3. **Plain-language opt-in:** `AGGRESSIVE`, `DANGEROUS`, `EXPERIMENTAL`, or
   hardware-risky techniques (`undocumented`, `smc`, `sp_abuse`,
   `interrupt_windows`, `rom_dependency`) are never applied silently — gain,
   risk, and required proof are explained plainly before opt-in.

### Progressive loading

Each `SKILL.md` is a lean dispatcher. The agent loads only the hard contract and
references matching the observed artifacts and bottlenecks, keeping unrelated
catalogs out of the context window.

### Deterministic tools

Bundled Python analyzers (mostly standard-library only) profile repositories,
parse z88dk/SDCC maps, rank winner families and ASM repeated-sequence outlining
candidates (`winner_census.py` `[outline_candidates]`), detect patterns, audit
ABI boundaries, verify artifact freshness, and inspect bundle metadata
(`bundle_info.py`).

### Adaptive and multi-agent execution

The standalone `workflow` skill acts as the shared execution control plane:

| Level | Strategy |
|---|---|
| **Light** | Main thread executes a bounded task directly. |
| **Medium** | Main thread runs one ordered multi-step stream directly. |
| **Heavy** | Main thread coordinates bounded independent workers in a flat topology. |

Before dispatching, `workflow` classifies every surface as
`primary-tree read-only`, `disposable-worktree-only`, or
`authorized primary-tree mutation`. Heavy delegation maps `explorer`,
`executor`, and `verifier` roles across `standard`, `strong`, and `max-standard`
tiers via live host schemas ([host adapters](skills/workflow/references/roles.md#host-adapters)).
See also the shared [authorization policy](skills/workflow/references/authorization.md).

### Targeted external research

Triggered only when local code/artifacts keep a material uncertainty (compiler
quirks, undocumented hardware behavior, firmware/ABI edge cases, or codec
archaeology). Research formulates minimal normalized signatures — never uploading
private code or project identifiers — and validates every finalist locally.

## Optional: shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.md) is the unattended applying
counterpart to `shrink-z80` for z88dk projects. Inside a disposable git worktree
branch, it proposes one routine size reduction at a time via a configured LLM
provider (`anthropic`, `openai`, or `openai-compatible` endpoints), rebuilds all
targets, checks total size and project tests, optionally runs deterministic
baseline-vs-candidate vector checks on `z88dk-ticks` (`[[verify.ticks]]`), and
requires an independent model review before creating one reversible commit per
accepted routine.

It requires Python 3.11+, its own setup (`python3 tools/shrink-agent/install.py`
for Anthropic, or OpenAI-compatible provider config), and honors a `--max-usd`
cap (`$2` default). `/shrink-z80 agent` runs the census first and asks before
launching.

## Recommended artifacts

| Evidence | Usefulness |
|---|---|
| `.asm`, `.s`, `.c`, `.h` | Source semantics, ABI boundaries, idioms, and reachability. |
| `.map`, `.sym` | Sections, banks, library pulls, symbols, and stack gap. |
| `.lst` or compiler-generated ASM | Real SDCC/sccz80 codegen and peephole cost. |
| Binaries, `.tap`, `.nex`, assets | Exact byte footprint, compressibility, and delta proof. |
| Build scripts and flags | Reproducibility and active toolchain/target switches. |
| Target budgets and policies | Per-target ceilings, forbidden techniques, and ranking weights. |

## Safety and limitations

- Analyses are read-only by default; builds and experiments use disposable git
  worktrees.
- `workflow` never widens permissions declared by a domain skill or project
  policy.
- `develop-z80`, `organize-z80`, `debug-z80`, `document-z80`, and
  `port-spectranext` restrict primary-tree writes strictly to their documented
  gates.
- `send-bridgezx` never retries an uncertain transfer and verifies named
  machines by Wi-Fi MAC before sending bytes.
- Bundled analyzers run locally with zero network access (except explicit
  external research or `shrink-agent` LLM API calls).
- This bundle is not a compiler, cycle-accurate hardware profiler, or formal
  verifier; self-modifying code, `SP` tricks, `DI`/`EI` windows, and
  undocumented opcodes require explicit risk tags and real target verification.

## Repository structure

- `skills/<name>/`: `SKILL.md`, `agents/openai.yaml`, references, and scripts.
- `scripts/`: host installers, `bundle_info.py`, `run_in_worktree.py`,
  `validate_skills.py`, `run_behavior_evals.py`, and test suites.
- `tools/shrink-agent/`: optional multi-provider unattended size-reduction loop
  and `verify_ticks.py`.
- `evals/`: routing, evidence, and policy suites with fixtures; generated results
  stay ignored under `evals/results/`.
- `agent_docs/`: selective context governed by [AGENTS.md](AGENTS.md).
- `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json`: aligned
  host manifests sharing version `0.11.1`.

See the [repository map](agent_docs/project_structure.md) and
[CHANGELOG.md](CHANGELOG.md).

## Development and validation

Install validation and test dependencies:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` and invoke
`python`.

Run the full local checks from the repository root:

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` checks all eleven skills without modifying files. `pytest`
runs tests across `scripts/`, `optimize-z80`, `send-bridgezx`, `shrink-agent`,
documentation link/parity (`scripts/test_docs_parity.py`), and `bundle_info.py`.

### Behavior evals (Codex only)

Behavior evaluations drive isolated read-only Codex CLI sessions separately from
`pytest`:

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

Live runs require the installed Codex plugin version and file hashes to match
`.codex-plugin/plugin.json`. See [policy evaluation](evals/POLICY.md) for the
opt-in policy suite. Historical `evals/baseline.json` records past runs only.

The runner automatically detects the enabled `z80-skills` installation in any
marketplace. If several are enabled, select one with
`--plugin z80-skills@marketplace-name`.

## License

This project is licensed under the [MIT License](LICENSE).

Copyright © 2026 M. Ignacio Monge García.
