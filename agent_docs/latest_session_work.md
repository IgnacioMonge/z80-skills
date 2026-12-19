# Latest Session Work

## Verification Handoff

Run [validation](../README.md#development-and-validation) from the repo root
with the host-approved Python. Audit and shrink smoke tests run separately
from pytest. Use `scripts/run_behavior_evals.py --dry-run` for default cases.
Policy cases are opt-in.

After a release, reinstall from the personal marketplace. Before live runs,
verify version and hashes with `--check-installed` from a clean checkout.
The [runner](../scripts/run_behavior_evals.py) also hashes ignored builds under `tools/`.

In build tests, use `python_for_shell` as production does and compare
executable identity across Windows path spellings. Preserve
[BridgeZX preparation cancellation](../skills/send-bridgezx/scripts/test_bridgezx_transfer.py),
[named timing-annotation parsing](../skills/optimize-z80/scripts/test_tstate_estimate.py) and
[freshness fixtures independent of subprocess duration](../skills/shrink-z80/tests/run_smoke.py).

## Verified History

On 2026-09-04, 0.8.0 passed 71 unit tests, all 11 skill validations, manifest
checks and both smoke suites. The [live baseline](../evals/baseline.json)
records 34 routing and four evidence cases on 0.8.0 and five routing cases
on 0.8.4 (2026-10-09). All passed with the runtime-default model. Limit claims
to the tested versions and cases. See the [diary](project_diary.md) for rationale.
