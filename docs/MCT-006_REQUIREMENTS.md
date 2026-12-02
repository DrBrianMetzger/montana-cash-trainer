# MCT-006 orchestration requirements

## Scope and authority

The product owner submits a request and makes approval decisions. The workflow determines each handoff and routes QA defects to Engineering. Role output is a proposal or evidence within the assigned role’s authority. An authorized human decides requirements, sensitive data and schema work, new spending, scope expansion, and production release. The engine records release outcomes and does not merge, deploy, or administer GitHub.

Start with an operator-controlled local state store and CLI, a structured execution boundary, and a narrow GitHub evidence integration. A Codex delegation session can exercise independent roles under supervision. A durable workflow and a runtime capable of dispatching agents are separate components. For a supported persistent executor, verify authentication, execution isolation, authorization, runtime cost and result reconciliation before activating it. Keep work-item metadata apart from poker application data and keep credentials, private player records and raw screenshots out of the workflow store.

## Acceptance criteria

| ID | Observable behavior |
|---|---|
| O-01 | Create, list and inspect assignments, approve through the appropriate operator path, resume pending execution, and cancel from the CLI. Inspection surfaces request, criteria and approvals, assigned role, current state, branch and issue/PR references, candidate SHA, timestamps, test/screenshot references, defects, repairs, blockers and release status. |
| O-02 | Enforce the permitted state transitions and role boundaries below. Validate versioned structured role inputs and outputs. A submission with the wrong assignment, role, criteria revision or candidate SHA cannot advance the workflow. |
| O-03 | Require explicit human approval for requirements and for disclosed sensitive data, database schema, new spending or scope expansion. Bind approvals to scope and requirements revisions. Bind release decisions to the exact candidate SHA and associated evidence. If the SHA or approved scope changes, the corresponding earlier approval cannot be reused. |
| O-04 | Use five role-specific execution contracts. Each invocation receives the minimum context and authorizations required by the role. Required result fields are assignment, role, candidate revision, work performed, evidence, outcome, next-action recommendation and blockers. Require an independent QA context where delegation supports it. An Engineer's report cannot substitute for QA or human authorization. |
| O-05 | Persist each real defect, its criterion, expected and actual results, reproduction and evidence. Route it to Engineering and send the corrected candidate back to independent QA. Preserve approved acceptance criteria and test expectations. Allow at most three software repair attempts per assignment. Infrastructure delivery or transient execution retries do not count. Escalate an exhausted budget or an attempted change to approved criteria. |
| O-06 | Restart the process and recover the last durable state and pending role. A repeated delivery or result cannot advance a completed handoff twice. Coordinate competing transition writes and journal decisions. For interrupted execution that may have mutated an external service, reconcile the previously recorded operation or require operator verification before retry. |
| O-07 | Link a GitHub issue and draft PR, verify the authorized branch and full candidate SHA, and attach exact-commit CI and artifact metadata. A check for a different head or unavailable evidence cannot satisfy an exact-candidate gate. Keep branch protection, merge and release permissions outside the execution identity. |
| O-08 | Run deterministic workflow tests with simulated agent outputs and report them as simulation. Run one actual supervised scenario with separate delegated contexts if supported without unapproved expenditure. A missing live executor or credential produces an explicit blocker and cannot be reported as autonomous operation. |
| O-09 | Preserve the repository and browser baselines and report exact-candidate CI. Keep hosted staging and live recovery separate from local and browser evidence. Document the next supervised feature pilot and the planned graphical Command Center interface. |

## Permitted progression

| State | Authorized transition and evidence |
|---|---|
| Submitted | Start Product Architect work and record the assignment and invocation. |
| Requirements in progress | Product Architect hands off versioned criteria, scope, risks and required approvers to **Awaiting requirements approval**. |
| Awaiting requirements approval | Authorized human records a decision for the current requirements revision and the required risk gates. Approval advances to **Approved**. A material revision returns to requirements work and needs a new approval. |
| Approved | Dispatch Software Engineering in the authorized branch context and enter **Development in progress**. |
| Development in progress | Engineer records the candidate and implementation evidence, then the engine dispatches independent QA and enters **QA in progress**. |
| QA in progress | QA records criterion-level evidence against the exact candidate. A pass advances to **Integration in progress**. A defect advances to **QA failed**. Infrastructure errors or invalid reports use the interruption path. |
| QA failed | Engine routes validated defects to Engineering and enters **Repair in progress** if the repair budget permits. An exhausted budget or scope or isolation violation escalates to **Blocked**. |
| Repair in progress | Engineer records the repair attempt and new candidate. Prior candidate verification is invalid for the new SHA. Dispatch independent QA on the new candidate and return to **QA in progress**. |
| Integration in progress | Integration records matching regression, browser, CI and staging evidence as required. An unavailable required staging gate moves to **Awaiting staging**. A verified candidate moves to **Awaiting release approval** with the Release Manager's recommendation or awaits that recommendation there. |
| Awaiting staging | Resume authorized staging verification when prerequisites are available. Advance only when applicable exact-candidate evidence is recorded. |
| Awaiting release approval | An authorized human considers the exact candidate, requirements and verification evidence. A change in the candidate invalidates stale evidence and returns that candidate to the applicable verification steps. **Released** can be recorded after a separately authorized release has been confirmed. A recommendation or approval alone does not perform a release. |
| Released | Terminal state for the verified release record. Further work uses a new assignment. |
| Blocked | Persist the reason and interrupted stage. Resume only after an authorized operator resolves the prerequisite or reconciles ambiguous execution. |
| Cancelled | Terminal state. Preserve the audit history and reject subsequent output for the assignment. |

A permitted operator may cancel an active assignment. Role recommendations cannot authorize actions reserved for operators. The workflow distinguishes a candidate's exact head checks, a later merge-candidate check against a changed base, and live hosted staging. An offline pilot may exercise the review handoff while separately recording that production authorization and hosted recovery remain pending.

## Decisions to retain for the owner

Confirm the operator identity model, who may approve each sensitive gate, what counts as material scope change, where the durable executor may run, provider budget limits, artifact access and retention, and when hosted staging is mandatory. Local pilot operator access is an operating-system trust boundary. A future hosted service needs verified authentication and authorization rather than trusting a submitted role or display name.
