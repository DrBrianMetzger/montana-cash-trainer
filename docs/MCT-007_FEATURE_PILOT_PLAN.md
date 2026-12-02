# MCT-007 end-to-end feature pilot

## Goal and scope

Run one actual, supervised feature assignment through the MCT-006 engine. Evaluate whether the owner can submit a request, approve requirements, inspect independent QA evidence, and receive a release recommendation without manually relaying handoffs. Retain evidence that distinguishes actual delegated runs from simulated contract tests.

**Proposed feature for owner approval:** Give HandLogger's compact betting-action controls descriptive names. On the synthetic Zebra hand, the controls for the active player should make the supported actions understandable in the browser's accessibility tree. Keep the existing rules, recorded action data, seat state, and save workflow. Independent MCT-005 QA found that single-letter control names do not identify the action or player. This pilot does not authorize unrelated visual changes or a production release. [Visual QA](MCT-005_VISUAL_QA.md)

## Prerequisites

- The owner approves the limited feature and criteria, one authorized pilot branch, participant identities, and the workflow's GitHub scope. Draft PR #1 stays on the existing development branch until its independent review.
- Confirm actual execution from the selected runner, distinct Engineering and QA contexts, any authentication and installation needs, and the costs and limits of that runner. If actual dispatch cannot work with approved access and spend, stop at the explicit blocker and preserve resumable state.
- Use the isolated browser harness, temporary local staging data and synthetic fixtures. Hosted staging is a separate gate requiring the resources and owner approvals in the [staging plan](MCT-005_STAGING_PLAN.md). Keep production credentials, database and deployment permissions outside the pilot.
- Set a durable state path and backup location under operator control. Record the starting base SHA, branch, issue or assignment ID, and the exact-head workflow and evidence policy.

## Proposed acceptance criteria

| ID | Evidence |
|---|---|
| MCT007-AC-01 | The owner submits the assignment and approves one recorded criteria revision. Engineering cannot start before approval. Any material or scope change routes back for approval. |
| MCT007-AC-02 | Engineering applies one reviewable change to the authorized branch. At the agreed 1440 × 900, 390 × 844 and 360 × 800 viewports, the independent browser test finds the correct available betting action controls by meaningful role and name. QA independently verifies keyboard focus and activation, the approved layout expectations, and that candidate changes preserve the approved assertions and CI behavior. GitHub metadata alone does not establish what the candidate's workflow or tests execute. |
| MCT007-AC-03 | Existing HandLogger interaction, save, and reopen checks still pass. Compare expected recorded action payloads and the linked hand and seat identities. Exact-head regression and Playwright results and screenshot evidence are attached to the same candidate. |
| MCT007-AC-04 | Interrupt the runner after integration evidence is stored and before the next handoff. Resume the same assignment ID and preserve history and approval state. Audit the work item, handoffs and GitHub links for duplicated effects. |
| MCT007-AC-05 | Genuine QA defects route to Engineering with expected behavior, actual behavior, a reproducible case and evidence. Record the number of repair attempts actually used. When the initial candidate passes, record zero repairs. Use existing simulated tests to demonstrate exhausted repair budgets. |
| MCT007-AC-06 | Release evidence names the exact candidate SHA, current base, independent QA and CI outputs, open staging or visual gates and responsible approver. Demonstrate that a stale candidate or missing evidence cannot advance. Leave main, deployment and live data untouched. |

## Pilot run and recovery

1. **Submit and approve.** Create one assignment linked to a GitHub issue when the repo owner authorizes it. Use the MCT-006 supported interface to send the request to Product. Have a separate authorized human approve the numbered criteria and scope.
2. **Build and independently test.** Let the engine route the approved assignment to Engineering, then send the resulting candidate to QA. Use both desktop and mobile browser evidence. Surface any blocker or real QA defect in the assignment audit trail. Escalate after at most three code repair attempts for the assignment. Keep execution transport retries separate from code repairs.
3. **Integrate and resume.** Integrate the matching candidate, capture CI and runtime evidence, then stop and resume the process. Compare handoff IDs, logged attempts, GitHub run IDs and release gate state before and after interruption. Reconcile any uncertain delivery with the external record before retrying it.
4. **Review and report.** Publish a supervised pilot report listing role identities, candidate SHAs, approved criteria, exact test evidence, any repair history and the recovery check. Release Manager issues a recommendation. An unprovisioned staging requirement stays visibly blocked. A merge or production promotion requires a later, explicit authorization.

**Exit gate:** One traceable assignment completes the authorized phases without duplicate handoffs or silent state loss. The report lists any unexecuted roles, unavailable credentials, incurred or approved costs, and blocked remote checks as separate dispositions. Production remains outside the pilot.
