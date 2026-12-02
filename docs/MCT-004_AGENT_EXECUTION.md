# MCT-004 supervised agent execution

The lead architect coordinated five delegated agents on the existing development branch. Production, repository settings, and live staging were outside this execution.

| Role | Assignment and handoff |
|---|---|
| Product Architect | Defined seven numbered acceptance criteria and the bounded staging snapshot design before implementation. Handed the [requirements](PERSISTENCE_REQUIREMENTS.md) to Engineering and QA. |
| Software Engineer | Owned the active HandLogger path, versioned snapshot handling, staging configuration guard, and persistence tests. The lead architect implemented and tested the TrainingDB backup and restore path. |
| QA Engineer | Confirmed the 167-test starting baseline and independently prepared credential-free persistence and failure probes. Sent reproduced defects to the responsible implementation owner and independently retested repairs. |
| Integration Engineer | Inventoried all application data stores, documented actual storage and recovery boundaries, and independently checked the candidate's regression and room behavior. |
| Release Manager | Defined the [MCT-005 staging plan](MCT-005_STAGING_PLAN.md), including owner authorization, exact config, per-store recovery evidence and rollout gates. Reviewed readiness with the draft PR and CI evidence. |

## Repair record

| Issue | Reproduction | Repair and verification |
|---|---|---|
| QA-004-01 | A version 1 file with a new session followed by a prediction missing `hand_key` imported successfully. App hydration subsequently called `.split()` on the missing value. Malformed persona profiles could also enter the store and break their reader. | Attempt 1 added validation of prediction keys, persona application fields and reference identities inside the single restore transaction. QA reproduced the cases and verified that the faulty rows and preceding session were absent after rejection. |

The repair budget was at most three attempts per defect. Tests were run against temporary SQLite databases and fake stores with no production access.

## Independent QA evidence

QA independently ran the first candidate plus eight supplemental probes, for 189 passes with outgoing connections blocked. The probes recovered a saved hand after closing and recreating the renderer, verified its roster and seat IDs, betting order and board cards, rejected a stale writer, and confirmed that an ambiguous save could be retried without duplicating the hand. The renderer preserved the draft through write and read outages. Backup probes also verified v1 recovery, repeat import, invalid data rejection, and SQL failure rollback. The active HandLogger test used a fake remote store and fresh in-memory connections.

## Integration evidence

Integration independently passed all 181 first-candidate repository tests, checked syntax for 109 Python files, and imported 10 affected modules. Six separate smoke flows exercised HandLogger, Montana Practice Table, Helena Player Pool, High Stakes Decision Lab, Pluribus Trainer, and Adaptive Drills. The probes verified test records and writes with temporary storage and mocked remote responses. The network audit recorded zero socket operations.

A final follow-up added a regression for publishing both halves of a player seat move in one snapshot update. The final repository suite contains 182 cases.

## Deployment evidence boundary

Local reopen preserves the original SQLite file. The simulated snapshot path reopens with an empty working database using fake remote state. Live staging restart, fresh redeployment, schema policy, scale, and provider recovery remain MCT-005 gates.
