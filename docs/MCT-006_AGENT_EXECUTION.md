# MCT-006 supervised agent execution

| Role | Actual assignment and handoff |
|---|---|
| Product Architect | Defined O-01 through O-09 and the approval boundaries. Later received a real, restricted requirements request published by the new CLI spool and returned a versioned role response. |
| Software Engineer | Implemented the contracts, transactional state engine, leases, repair routing and approvals. The lead architect implemented the operator CLI and execution adapters. |
| QA Engineer | Reviewed execution permissions, independently tested restart, replay, identity, repair limits and approvals, and returned reproducible defects for correction. |
| Integration Engineer | Implemented the exact-head read-only GitHub verifier and approved-baseline integrity check, then ran independent local verification. |
| Release Manager | Reviewed permissions and release readiness, prepared MCT-007 and MCT-008, and independently checked remote evidence. |

## Actual delegated scenario

The supervisor created `MCT-006-SUPERVISED` on an isolated temporary SQLite database and linked the development branch and draft PR #1. A CLI process leased the Product Architect role and published one immutable request. The request asked for measurable accessible-name, keyboard and viewport criteria for a future HandLogger pilot with no application or database writes.

A distinct Codex Product Architect read that request and supplied three structured criteria. The supervisor relayed the result through `respond` without approving it. A new CLI process resumed the operation and stored one handoff. Another process replayed resume and returned the same state and version. The journal contained exactly three events: assignment submission, operation claim and completed handoff. The CLI denied the agent's identity at the human approval command. The assignment stopped at `awaiting_requirements_approval` with zero approvals, software repairs, release actions or additional API expenditure.

This demonstrates actual delegated requirements execution through the durable handoff. The separate scripted command-worker test exercises automatic routing through all five roles, an explicitly synthetic QA failure and repair, and review of the new candidate. It demonstrates the routing and gating mechanics using simulated outputs. The product owner did not approve the real pilot's criteria or authorize an unattended live worker. MCT-007 is the proposed full feature pilot.

## Independent QA and repair

| Finding | Reproduction and correction |
|---|---|
| QA-006-01 · audit views | The CLI's named handoff view returned an empty list even though the audit contained a completed product handoff. It read keys absent from the state snapshot. Attempt 1 projected handoffs, defects and completed repair history from the durable audit and returned a consistent empty release-evidence list. Independent QA passed the original reproduction. |
| QA-006-02 · reclaimed role identity | When a different actor reclaimed a lease, the operation's current actor could replace the former identity. That identity was then omitted from the live-operation check for human and cross-role authorization. Attempt 1 checked append-only claim history. Independent QA verified that the first actor remained ineligible for approval or independent QA after reassignment. |
| QA-006-03 · equivalent concurrent CI receipt | Two runners observed the same passing exact-head run at different times. The raw receipt included the volatile observation metadata and the second completion was incorrectly treated as a conflict. Attempt 1 canonicalized the verified evidence before hashing and prevented a fenced runner from blocking an operation another worker accepted. Independent QA verified two deliveries produce one integration handoff. Trusted artifact URLs and digests remain available in the release bundle. |

The initial three-event pilot predates the final delivery-namespace binding. A new operation in the final build also journals its executor binding and rejects another spool or adapter for the same operation.

Integration independently verified the GitHub reader against the previous exact candidate using public read-only metadata, and confirmed nine Playwright cases and 27 checkpoints on that unchanged application baseline. The full MCT-006 local suite passed 238 cases. A live dedicated GitHub token was not configured, so its transport was verified with an offline test.

The repair budget is three actual software attempts per assignment. Simulated role failures, pre-dispatch infrastructure failures, lease recovery, and GitHub verification retries are tracked separately. See the [runbook](MCT-006_ORCHESTRATION_RUNBOOK.md) and [exact-head draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks).
