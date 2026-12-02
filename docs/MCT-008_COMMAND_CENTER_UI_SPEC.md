# MCT-008 graphical Command Center interface specification

## Purpose

Provide a graphical interface over the MCT-006 orchestration engine. The owner submits features, approves a specific criteria revision, follows role handoffs, reviews QA and release evidence, and sees blockers on one screen. Use the same engine commands and persistent workflow store as the CLI. The GUI is a client of the existing authorization and transition model.

Start as a restricted operator application independent of the poker player's Streamlit app. Confirm the frontend stack and deployment owner after the MCT-007 pilot. Shared session state, user data, hosting and database credentials stay separate.

## Roles and primary views

| View | What the user sees and can do |
|---|---|
| Assignment list | Assignment IDs and titles, current state, assigned role, current candidate and last activity. Filter by state, repository or owner. Open an assignment or submit a request. |
| Assignment detail | Requested outcome, approved criteria revision, active candidate and branch or draft PR. Show the owner-required next action, current blocker, last completed role and queue status. |
| Activity timeline | Ordered state transitions, handoffs, actor, timestamp and correlation or attempt IDs. Present the prior and new states with a short outcome. Distinguish actual execution, simulated run, and human action in text. |
| Requirements and approvals | Show the submitted scope, criteria revision, proposed sensitive data or schema changes, cost and scope requests, and the exact approvals the engine permits. Identify invalidated approvals and the revision change that invalidated them. |
| QA and repair | Map each defect to a criterion, candidate, repro steps, expected and actual behavior, evidence and repair attempts. Distinguish an infrastructure retry from a code repair. Display the assignment's remaining allowed repair attempts. |
| Evidence and release | Show the exact candidate, tested base, CI job and artifact links, viewport and screenshot evidence, staging disposition, open risks and the release recommendation. Keep approved visual references distinguishable from captured evidence. Mark expired, missing and stale evidence. |

## Interactions and permissions

- **Submit.** Collect a feature title, requested outcome, repository or issue link, scope, and any data, deployment, or cost flags. Display the returned assignment ID and original request. Use idempotency support for duplicate submissions where provided by the engine.
- **Approve or reject.** Present the decision, exact revision or candidate SHA, relevant verification evidence and scope. Require a confirmation that shows what the action authorizes. The engine returns the authorization decision and audit entry. Keep requirements, sensitive changes, spend and production release as separate approval gates.
- **Resume or cancel.** Show the active attempt, blockers and consequences. Submit a supported command only to the current state and candidate. Refresh from the store and show the engine rejection if another actor changed the assignment first.
- **Observe.** Read-only reviewers can inspect authorized artifacts and audit history. Engineers can see and submit only role-appropriate inputs and outputs. Independent QA and human approvals use authenticated identities and the engine's permissions. UI state is never the authorization source.
- **Release.** Display only actions exposed by the engine. Signing a recommendation or approval creates a bound audit record. Label an engine-only release milestone explicitly so it cannot be mistaken for a production deployment. The interface does not add merge, deployment or schema mutation actions. Production actions require separately authorized infrastructure and process.

## Data and integration contract

Use read queries for summaries, assignment details, handoffs, defects, approvals, artifacts, and available actions. Call the orchestration service boundary instead of giving the frontend direct access to the SQLite file. Invoke existing engine commands for mutations. A future local or network transport may wrap those commands without duplicating permission checks. Before enabling remote write controls, add authenticated sessions and server-side actor binding. The engine's local operator-name configuration alone does not authenticate a remote user. The server supplies actor identity from a trusted session. The client sends the assignment ID, expected workflow version and candidate where applicable, decision payload and an idempotency key. A stale or unauthorized command produces a visible error without an optimistic state change.

Render issue content, agent outputs, logs and screenshots as untrusted evidence. Sanitize displayed text and links, avoid executing embedded actions, and use access-controlled artifact links. Do not include credentials or unrelated user data in the interface. Preserve explicit candidate identity and lifecycle status when the app reconnects. Show durable data from the engine after refresh or interruption.

## Acceptance criteria

1. A new owner can submit and open an assignment, see criteria awaiting review, approve the exact revision, and follow assignment state and evidence without coordinating role handoffs manually.
2. A read-only actor cannot mutate, an implementing actor cannot self-approve, and stale approver screens cannot advance a changed assignment. Verify rejection both through the UI and through the engine command.
3. A failed QA run shows a structured defect, repair count and current owner. A blocked execution path identifies missing configuration or approval. A cancelled assignment and a resumed assignment remain traceable across reload.
4. Release review identifies old or mismatched evidence and prevents advancing with stale approval. Hosted verification remains visibly separate from offline CI and local staging.
5. Keyboard navigation, visible focus, accessible names, and status text support all primary actions. Verify at a representative desktop and narrow mobile viewport. Human review approves layout and reference screenshots where the product owner chooses to adopt them.

First deliver a restricted read-only dashboard over one supervised MCT-007 assignment. Add the supported submit, approve, resume and cancel commands after verifying authentication and concurrency policies. Validate release review with synthetic evidence before any broader deployment.
