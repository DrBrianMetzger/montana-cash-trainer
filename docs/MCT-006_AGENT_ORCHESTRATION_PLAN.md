# MCT-006 persistent agent orchestration plan

## Objective and boundary

Carry the supervised five-role workflow across restarts and operator handoffs. The MCT-003 through MCT-005 reports document separately delegated roles and evidence. MCT-006 would persist workflow state, permissions, approvals and evidence references. It supplies a release recommendation for human decision and keeps the draft PR and protected branch controls in place.

Start with one manually triggered candidate on the development branch. Use the browser and persistence gates available in the repository. Treat hosted staging gates as pending until the isolated service is provisioned and verified. Keep workflow state and evidence metadata separate from poker application data.

## State and recovery model

| Record | Minimum durable fields |
|---|---|
| Work item | Approved issue ID, repository, head and base SHA, acceptance criteria revision, scope, owner and current state. |
| Role run | Role identity, candidate SHA, input evidence IDs, start and finish times, tool/workflow run IDs, outcome and handoff. |
| Defect and repair | Criterion ID, expected and actual behavior, reproducer, sanitized evidence, responsible role, attempt count and resolution. |
| Evidence | Candidate SHA, test and environment identifiers, artifact URI and checksum, viewport when applicable, test counts, and reference screenshot approval state. |
| Approval | Authorized human identity, accepted scope, candidate and criteria SHA, timestamp, decision and reason. |
| Operation | Stable idempotency key, lease owner and expiry, transition version, delivery outcome and external operation ID. |

Persist state in an isolated operator-owned store with atomic compare-and-set transitions and an audit log. Select the provider with the owner before adding hosted infrastructure. Start with a local, testable adapter and one durable deployment backing during the pilot. Do not place raw screenshots, credentials, user histories, or test payloads in the transition store. Use artifact links with access controls and retain enough metadata to detect a stale or expired artifact.

Use an idempotency key derived from work item, role, candidate SHA, transition and attempt number. Acquire a lease before an external mutation and release it on completion. After a restart or ambiguous delivery, reconcile the remote GitHub check or artifact ID before retrying. Stale leases and duplicate callback events must leave exactly one durable transition. Candidate changes invalidate prior code, QA, integration and release evidence tied to the earlier SHA. Changes in criteria return to the Product Architect for human approval.

## Roles and transition gates

1. **Product Architect** records criteria, scope and decision gaps. A named human approves the criteria revision before Engineering starts.
2. **Software Engineer** works on the authorized branch and returns the numbered criteria, changed files and verification results bound to the candidate SHA.
3. **QA Engineer** independently runs and evaluates acceptance checks. QA records failed criteria with reproducible evidence and returns them to Engineering. Count actual implementation repair attempts per defect. Escalate after three attempted repairs or immediately for unclear criteria or data isolation violations. A retry of orchestration delivery does not count as an engineering repair.
4. **Integration Engineer** verifies the exact head, current base, existing regression and browser checks, and the separate staging gate where required. Bind artifacts to the corresponding execution revision. Verify approved references independently from generated screenshots.
5. **Release Manager** issues a go, conditional, or no-go recommendation with open criteria and environment gaps. A named human approves merge or production promotion through an independently authorized process. A green offline run alone authorizes review of the work.

Separate role credentials and enforce per-role permissions outside the role prompt. In particular, give QA a read-only workflow identity, restrict Engineering writes to approved branches, and keep provider administration and production credentials outside agent access. Use isolated fixtures and short-lived credentials when supported. Treat issue text, test output and browser console messages as untrusted inputs. Record only sanitized evidence and audit any requested external mutation.

## Implementation and acceptance

1. **Define the state contract.** Agree on owners, role permissions, transition rules, replay budget, artifact retention and the manual escape path. Add versioned schemas and synthetic histories for approval, defect repair and rejection.
2. **Implement resumed workflow state.** Build the storage adapter and event journal. Exercise a forced restart after a role completes and before a handoff is delivered. Verify retry deduplication, stale leases, competing transitions, and recovery of the last authorized state.
3. **Connect evidence.** Ingest local and GitHub exact-head test results and browser artifact metadata. Block later transitions for a missing, expired or mismatched artifact. Keep reference capture and reference approval as separate operations.
4. **Run one supervised pilot.** Use a synthetic work item to exercise the five role handoffs, record actual repair attempts, then simulate an unauthorized promotion and verify it is rejected. Report role identities, approvals and audit evidence. Expand the pilot only after owner review.

Done means an operator can stop and restart the pilot without losing an approval, repeating a mutation or promoting the wrong candidate. The audit record can reconstruct every state transition and link each release criterion to exact evidence. Unauthorized operators and role identities cannot approve their own work or deploy. Production release controls remain a human decision.

## Implemented pilot

The local state engine, command and spool execution adapters, read-only GitHub evidence, and operator commands are documented in the [orchestration runbook](MCT-006_ORCHESTRATION_RUNBOOK.md). The [execution report](MCT-006_AGENT_EXECUTION.md) records a real delegated requirements handoff and separates it from the simulated end-to-end system test. Production release and unattended provider execution remain separately authorized.
