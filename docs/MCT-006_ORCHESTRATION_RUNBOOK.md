# MCT-006 orchestration runbook

## Architecture and execution boundary

SQLite plus an explicit CLI provides a durable local pilot without a hosted service. The store applies role-specific transitions, leases and completion fencing, requirements and release gates, and an audit journal. Use a private directory under an operator-controlled account. Keep the database and spool separate from application data and Git checkouts. Back them up together with the workflow stopped or use SQLite's backup API and record the spool checkpoint. Keep credentials, player records and raw screenshots outside both stores.

For portable backups, audited spool relocation, and continuation in a new execution environment, use the [MCT-006B checkpoint runbook](MCT-006B_CHECKPOINTS.md).

| Mechanism | Use in this milestone |
|---|---|
| Codex delegation in an active session | Separate Product, Engineering, QA, Integration and Release contexts are available for supervised work. The session can deliver an actual delegated task through a durable spool, with a supervisor binding the result to the assigned actor. Session availability and delegation lifecycle remain outside the local CLI. |
| Local worker commands | An explicit executor invokes one operator-configured command for the leased role and automatically advances completed handoffs. The executable receives one versioned JSON request on stdin and returns one JSON response on stdout. Use a trusted wrapper around an approved provider or local tool. No workers are configured by default. |
| Codex CLI or agent API/SDK | The installed Codex CLI exposes non-interactive execution. A supported runtime still requires an approved account or provider, credentials, per-role isolation, supervised permission setup and a verified cost model. No paid API call or unattended Codex worker was activated in this milestone. |
| GitHub Actions | Runs exact-head regression and browser verification and publishes evidence. Pull requests and issues remain the review, tracking and audit interface. The orchestration integration reads metadata only and cannot dispatch a workflow, push, merge, deploy or administer the repository. |

The pilot trusts the local operator's OS account and configuration files. Human and agent actor IDs must be distinct. For real workers use isolated worktrees or sandboxes and separate scoped credentials. The generic subprocess wrapper does not provide a host sandbox. Do not run agents under the operator's OS account if they can inspect its database, approval configuration or spool. An owner-approved wrapper should connect to a separately isolated worker instead. Workers receive an ephemeral home and a scrubbed environment, with no inherited host tokens. Treat all request text and result fields as untrusted and keep worker diagnostics and artifacts sanitized.

## Start a supervised assignment

Create an operator-owned JSON configuration outside the repository. Use distinct IDs for each role and authorized human. These example IDs are illustrative.

```json
{
  "humans": ["product-owner"],
  "actors": {
    "product_architect": "product-context",
    "software_engineer": "engineering-context",
    "qa_engineer": "independent-qa-context",
    "integration_engineer": "integration-context",
    "release_manager": "release-context"
  },
  "repository": "DrBrianMetzger/montana-cash-trainer",
  "base_branch": "main"
}
```

Set shell variables for your private state and configuration paths. This example uses a new local assignment. Supply the approved baseline SHA and linked draft PR when eligible for GitHub validation.

```sh
mctctl() { python -m orchestration --db "$MCT_ORCHESTRATION_DB" --config "$MCT_ORCHESTRATION_CONFIG" "$@"; }
mctctl create MCT-PILOT --request-file "$MCT_FEATURE_REQUEST_FILE" \
  --branch mct-002-development-foundation --pr 1 --base-sha "$MCT_APPROVED_BASE_SHA"
mctctl resume MCT-PILOT --spool "$MCT_ORCHESTRATION_SPOOL"
mctctl inspect MCT-PILOT
```

`resume` publishes a pending operation and returns its ID. A supervised role reads only that operation's `request.json` and returns the documented response to the supervisor. Use `respond OPERATION_ID --spool PATH --output-file ROLE_RESULT.json` to publish it, then run `resume` again. A worker must not be given access to other role contexts, approval commands, or production resources. Repeat deliveries and identical responses are safe. An unfinished operation is pinned to its delivery spool and executor mode. Use the checkpoint runbook for an authorized spool relocation before resuming. If a process ran without returning a result, reconcile its actual outcome before resubmitting any operation. A worker that exited without confirmation is not silently replayed.

A human advances the requirements gate with `approve MCT-PILOT requirements --human product-owner --reason "Approved criteria revision"`. Declare additional gates on submission with `--gate sensitive_data`, `--gate database_schema`, `--gate paid_spend`, or `--gate scope_change` and record each approval separately. Product may propose additional gates. Before approval, a human may use `revise-requirements` with a replacement request; earlier decisions are invalidated. Scope expansion after approval requires a separately approved assignment. The execution adapter accepts only commands explicitly attested to have no incremental cost. The paid-spend approval record does not itself activate a paid provider. The operator verifies actual funding, scope and account setup before any future paid adapter can be activated.

To use command execution, configure a `commands` object keyed by role. Each entry has an `argv` array beginning with the absolute trusted executable, an absolute `cwd`, and `cost_free: true`. Pass `--executor command` to `resume`. Do not put secrets in argv, config or request files. A configured runner can resume the workflow without the product owner relaying each handoff. It pauses at missing credentials, approval or staging gates, explicit blockers, and exhausted repair budgets. Use separate worker identities and storage access for the role contexts, including QA.

## Inspect, verify and recover

- `list` and `inspect ASSIGNMENT` show the persisted state. `handoffs`, `defects`, `repairs` and `release-evidence` show the corresponding evidence and audit details. Use `cancel ASSIGNMENT` to record an authorized terminal cancellation.
- `verify-github ASSIGNMENT` checks the linked draft PR and current candidate, including the exact approved workflow jobs and unexpired artifact metadata. It also checks that the candidate descends from the approved baseline and preserves existing test and CI paths while allowing new tests. This structural check cannot detect semantic weakening outside those paths. Independent QA must still review behavior and the change set. A narrowly scoped `MCT_GITHUB_READ_TOKEN` is required for this adapter. The runner does not consult a general GitHub login. Do not pass that token to role workers. Independent CI evidence is required before Integration can advance.
- If provider evidence is temporarily unavailable after Integration returns, rerun `resume` when the evidence is available. The response remains delivered and the role is not launched again. For other recorded interruptions, review the audit before `unblock ASSIGNMENT --human ID --reason REASON`. Supply `--reconciled` only after checking an ambiguous prior operation and identifying its effect or confirming absence.
- With a linked PR, release approval rechecks the current PR head and exact CI evidence before recording the active candidate. It does not execute a merge or deployment. A separately authorized completed release can be recorded with `record-release` after the operator verifies the actual event. The draft PR and hosted staging remain separate review gates.

See [requirements](MCT-006_REQUIREMENTS.md), [staging provisioning](MCT-005_STAGING_PLAN.md), [MCT-007 pilot](MCT-007_FEATURE_PILOT_PLAN.md), and [MCT-008 interface specification](MCT-008_COMMAND_CENTER_UI_SPEC.md).
