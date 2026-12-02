# Portable Agent Roles

On Codex, use only Codex's documented built-in agent types. Other hosts follow
[Claude Code](#other-hosts-claude-code) and [Gemini / Antigravity](#other-hosts-gemini--antigravity).
Role behavior comes from the
self-contained task capsule, not from custom profiles installed outside this
plugin.

| Workflow role | Task name | Built-in agent type |
| --- | --- | --- |
| Investigator | `explorer` | `explorer` |
| Implementer | `executor` | `worker` |
| Verifier | `verifier` | `default` |

Spawn every role with `fork_turns="none"` and a self-contained capsule. Set
the selected model and effort explicitly when supported. Pass `agent_type`
only if the runtime exposes that parameter; otherwise express the role in the
capsule. Task names are stable labels, never custom agent profiles.

## Model and reasoning selection

Choose for the assignment, independently of role and workflow level. Keep the
main thread on its current model. These are starting preferences based on
runtime model descriptions, not measured price, speed, or quality rankings.
Check the live tool schema or runtime catalog before dispatch; it determines
available model IDs, supported efforts, and spawn parameters. Do not infer
availability from this table or transfer Codex model IDs to another host.

| Assignment | Preferred model | Initial reasoning effort |
| --- | --- | --- |
| Narrow lookup, mechanical edit, or execution of predefined checks with supplied expected results and acceptance rules | `gpt-6.1-sol` | `medium` |
| Cohesive coding, debugging, code review, or designing checks and judging evidence sufficiency | `gpt-6.1-sol` | `high` |
| General analysis, research synthesis, documentation, or mixed non-coding work | `gpt-6.1-sol` | `high` |
| Difficult causal reasoning, conflicting evidence, or high-risk contract analysis | `gpt-6.1-sol` | `xhigh` |

Use the table's initial effort for each assignment: `medium` for narrow
mechanical assignments, `high` for cohesive coding/review/analysis, and
`xhigh` for difficult causal or high-risk contract analysis. Do not raise Sol's
effort merely because a delegate or workflow is Heavy. Other effort levels
require explicit user choice or task-specific evidence, and must be supported
by the selected model.
The Astra opt-in below is an additional restriction, not an automatic escalation.

### Explicit Astra Medium opt-in

The four defaults above remain unchanged. For difficult causal reasoning,
conflicting evidence, or high-risk contract analysis only, the user may explicitly
request **Astra Medium**: `gpt-6-astra` with reasoning effort `medium`, subject to
the live runtime catalog. This is model effort, not the workflow Medium level.

- Require an explicit request naming Astra for the current assignment. Record
  its scope and source in the capsule. This policy, examples, past use, the main
  thread's model, high risk, a failed worker, or "use the best model" are not
  authorization. Do not solicit an upgrade merely because a task is difficult.
- Never choose Astra automatically, as a fallback, by parent-model inheritance,
  or through an unverified runtime default. The same restriction applies to
  runtime-advertised Astra aliases and variants; do not infer availability.
- Pin `medium`; do not increase its effort or substitute Astra Pro. If the exact
  requested model/effort cannot be selected, report the limitation before the
  dependent delegation. Do not silently substitute a different configuration.
- Authorization covers only the named causal/high-risk assignment and ends with
  it or when revoked. It neither changes the defaults nor authorizes other
  workers, future tasks, wider mutations, or extra agents. Existing dispatch
  gates still apply; keep the main thread on its current model.

Select a suitable model and effort upfront; do not require a failed attempt
at another effort first. Missing inputs, tools, permissions, or reproduction
evidence require fixing the capsule or reporting a blocker, not more reasoning.
If a worker's reasoning falls short, retain its evidence, identify the gap, and
choose either more effort or a better-suited model within the authorization
policy; this never grants an Astra opt-in. Stop the prior worker before
transferring mutable ownership; do not replay completed checks without cause.

An explicit user model or effort wins within the authorization policy; never
silently substitute it. For an unavailable non-explicit preference, select
another advertised, permitted model suited to the same assignment. Use the
runtime default only when its identity is verified and the Astra restriction is
satisfied. If no permitted selection can be established, do not dispatch; report
the limitation and continue authorized direct work unless multi-agent execution
was explicitly required. Disclose any fallback and lost effort pinning. If an
explicit choice cannot be honored, report the limitation before dependent work.
Record requested settings and runtime-confirmed settings separately; do not
infer actual identity from a worker's prose.

## Other hosts: Claude Code

The tables above are Codex-specific. On Claude Code the delegation primitive is
the `Agent` tool; map roles and models as follows and keep every other rule in
this file unchanged.

| Workflow role | Claude `subagent_type` | Capsule note |
| --- | --- | --- |
| Investigator | `Explore` | read-only by construction |
| Implementer | `general-purpose` | capsule names the disjoint write surface |
| Verifier | `general-purpose` | fresh context; capsule forbids edits |

- Every Claude subagent starts with fresh context, which already satisfies the
  `fork_turns="none"` requirement; there is no parameter to set. Task names go
  in `description`.
- Pass `model` explicitly: `opus` for difficult causal reasoning, conflicting
  evidence, high-risk contract analysis, and judgment-bearing coding or review;
  `sonnet` for narrow lookups, mechanical edits, and predefined checks. Codex
  model IDs (`gpt-*`) are never valid `model` values here.
- Reasoning effort is not an `Agent` parameter. Omit it and record
  `effort: not exposed by host` in the requested/confirmed settings; do not
  emulate it with longer prompts.
- The Astra Medium opt-in has no Claude equivalent. Treat an explicit Astra
  request as an unavailable explicit choice: report the limitation before the
  dependent delegation and continue within the defaults above.

## Other hosts: Gemini / Antigravity

On Gemini / Antigravity runtimes exposing `invoke_subagent`, map roles and
models as follows while keeping every other rule in this file unchanged:

| Workflow role | `TypeName` | Capsule note |
| --- | --- | --- |
| Investigator | `research` | read-only tools by construction |
| Implementer | `self` | capsule names the disjoint write surface |
| Verifier | `self` | fresh context; capsule forbids edits |

- Every `invoke_subagent` call starts with a fresh conversation context
  (satisfying `fork_turns="none"`). Put the role and task name in `Role`.
- Default `Model` to `"inherit"` unless the user explicitly requests a
  different advertised tier (`"flash_lite"`, `"flash"`, or `"pro"`). Never pass
  Codex (`gpt-*`) or Claude (`opus`/`sonnet`) model IDs.
- Resume an existing worker with `send_message` using its `conversationId`
  rather than spawning a duplicate subagent.

## Capsule contracts

Workers must not spawn children; the main thread owns dispatch and model changes.

Executing predefined checks and recording their outcomes is mechanical;
designing checks, assessing coverage, or deciding whether evidence proves a
contract requires judgment, even when the acceptance criterion is explicit.
Mechanical execution does not certify correctness beyond the supplied checks.
Choose the model for the hardest reasoning obligation in a mixed assignment;
the `verifier` role never determines the model.

- **Investigator:** remain read-only; trace the assigned surface and return
  evidence with paths, symbols, commands, and unresolved uncertainty.
- **Implementer:** own only named files or responsibility; preserve unrelated
  work; make the smallest coherent change and run the requested check.
- **Verifier:** independently test the supplied acceptance criteria; do not fix
  production, test, fixture, mock, or test-data defects. Treat the implementer's
  report and rationale as unverified claims and check them against the diff and
  evidence. Classify each finding as missing, extra, or misunderstood against
  the requested outcome, and as blocking (a failed criterion or a defect that
  makes the work untrustworthy) or minor. Only blocking findings enter the repair
  loop; report minor findings upward. Report a requirement the diff cannot prove
  as unverifiable for the main thread instead of widening the search. Return
  exact commands, outcomes, file:line references, and residual risk; send
  repairs to the assigned implementer.

## Upward report contract

Keep each worker's final report within 250 words and describe the knowledge
delta, not the activity transcript: status, outcome, contract changes,
invalidated assumptions, verification evidence, residual risk, decision
required, and exact references. Use `Decision required: none` explicitly when
appropriate. Keep raw logs, large diffs, diagnostics, inventories, and verbose
test output in the retained worker thread or a referenced artifact. The main
thread opens that detail only for a material contradiction, uncertainty, or
high-risk integration boundary.

Status is exactly one of:

- `DONE`: the assigned outcome is met with evidence.
- `DONE_WITH_CONCERNS`: the outcome is met, but the worker names a doubt.
  Resolve correctness or scope concerns before verification; record
  observations.
- `NEEDS_CONTEXT`: a named input is missing. Supply it and resume the same
  worker.
- `BLOCKED`: the capsule cannot be completed as written. Fix the capsule, split
  the work, change model/effort under the selection policy, or rule on the
  defect; never resend it unchanged.

Workers report doubtful work as `DONE_WITH_CONCERNS`, never as `DONE`.

Apply the [mutation boundary](../SKILL.md#mutation-boundary) before spawning.
Investigators and verifiers remain read-only; implementers own only the assigned
write surface. The role contract remains identical regardless of model.
