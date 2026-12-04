# Portable Agent Roles

Use built-in delegation primitives exposed by the active host runtime rather
than custom external agent profiles. Role behavior comes from the
self-contained task capsule, not from custom profiles installed outside this
plugin.

| Workflow role | Task name | Capability & isolation contract |
| --- | --- | --- |
| Investigator | `explorer` | Fresh context; read-only inspection and evidence return |
| Implementer | `executor` | Fresh context; owns an assigned disjoint write surface |
| Verifier | `verifier` | Fresh context; read-only independent check of criteria |

Spawn every role with fresh context (no inherited parent conversation turns)
and a self-contained capsule. Set the selected model tier and reasoning effort
explicitly when the host runtime supports those parameters; pass the host's
built-in agent type when exposed, otherwise express the role directly in the
capsule. Task names are stable labels, never custom agent profiles.

## Model and reasoning selection

Choose the capability tier and reasoning effort for the assignment,
independently of role and workflow level. Keep the main thread on its current
model. These are starting preferences based on assignment complexity, not
measured price, speed, or quality rankings. Check the live tool schema or
runtime catalog before dispatch; it determines available model IDs, supported
efforts, and spawn parameters. Do not assume availability from this table or
transfer one host's model IDs to another host.

| Assignment | Preferred tier | Initial reasoning effort (when exposed) |
| --- | --- | --- |
| Narrow lookup, mechanical edit, or execution of predefined checks with supplied expected results and acceptance rules | `standard` | `medium` |
| Cohesive coding, debugging, code review, or designing checks and judging evidence sufficiency | `strong` | `high` |
| General analysis, research synthesis, documentation, or mixed non-coding work | `strong` | `high` |
| Difficult causal reasoning, conflicting evidence, or high-risk contract analysis | `max-standard` | `xhigh` |

Use the table's initial effort (or the closest host-supported equivalent) for
each assignment: `medium` for narrow mechanical assignments, `high` for
cohesive coding/review/analysis, and `xhigh` for difficult causal or high-risk
contract analysis. Do not raise model tier or effort merely because a delegate
or workflow is Heavy. Other effort levels require explicit user choice or
task-specific evidence, and must be supported by the selected model.

### Restricted or higher-cost tier opt-in

The defaults above cover standard execution. Escalating to a restricted,
premium, or higher-cost model tier/effort requires an explicit,
assignment-scoped user request:

- Require an explicit user request naming that tier or model for the current
  assignment. Record its scope and source in the capsule. Policy text,
  examples, past use, the main thread's model, high risk, a failed worker, or
  "use the best model" are not authorization. Do not solicit an upgrade merely
  because a task is difficult.
- Never select a restricted or higher-cost tier automatically, as a fallback, by
  parent-model inheritance, or through an unverified runtime default. The same
  restriction applies to runtime-advertised aliases and variants; do not infer
  availability.
- Pin any requested effort level literally when supported; do not silently
  raise it or substitute a costlier variant. If the exact requested
  model/effort cannot be selected, report the limitation before the dependent
  delegation rather than substituting silently.
- Authorization covers only the named assignment and ends with it or when
  revoked. It neither changes defaults nor authorizes other workers, future
  tasks, wider mutations, or extra agents. Existing dispatch gates still apply;
  keep the main thread on its current model.

Select a suitable tier and effort upfront; do not require a failed attempt at
another effort first. Missing inputs, tools, permissions, or reproduction
evidence require fixing the capsule or reporting a blocker, not more reasoning.
If a worker's reasoning falls short, retain its evidence, identify the gap, and
choose either more effort or a better-suited model within the authorization
policy; this never grants a restricted-tier opt-in. Stop the prior worker before
transferring mutable ownership; do not replay completed checks without cause.

An explicit user model or effort wins within the authorization policy; never
silently substitute it. For an unavailable non-explicit preference, select
another advertised, permitted model suited to the same assignment. Use the
runtime default only when its identity is verified and any restricted-tier gate
is satisfied. If no permitted selection can be established, do not dispatch;
report the limitation and continue authorized direct work unless multi-agent
execution was explicitly required. Disclose any fallback and lost effort
pinning. Record requested settings and runtime-confirmed settings separately;
do not infer actual identity from a worker's prose.

## Host adapters

Map only delegation primitives to the active host runtime while keeping every
rule in this file unchanged. Always inspect the live tool schema and runtime
model catalog rather than hardcoding obsolete vendor model IDs:

- **Generic subagent runtime:** check the live delegation tool schema, require
  fresh context, inherit the main model or select the closest advertised tier
  matching the assignment table, and resume existing workers rather than
  spawning duplicates.
- **Codex:** use Codex's built-in agent types (`explorer` for Investigator,
  `worker` for Implementer, `default` for Verifier) with `fork_turns="none"`;
  select concrete model and reasoning effort from the live Codex catalog.
- **Claude Code:** use the `Agent` tool (`Explore` for read-only Investigator,
  `general-purpose` for Implementer and Verifier with fresh context); put task
  names in `description`, select an advertised model tier from the live catalog
  matching the assignment table, and omit effort if not exposed (`effort: not
  exposed by host`).
- **Gemini / Antigravity:** use `invoke_subagent` (`TypeName="research"` for
  Investigator, `TypeName="self"` for Implementer and Verifier), which starts
  fresh context; put the role and task name in `Role`, default `Model` to
  `"inherit"` unless the user requests an advertised tier (`"flash_lite"`,
  `"flash"`, `"pro"`), and resume with `send_message` using `conversationId`.
- **Other runtimes (e.g., Grok Build or custom hosts):** use live delegation
  tools when exposed with the same fresh-context and disjoint-write
  boundaries; if subagents are unavailable, continue directly and report the
  limitation.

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
