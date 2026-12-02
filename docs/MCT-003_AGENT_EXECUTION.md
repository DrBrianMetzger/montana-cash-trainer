# MCT-003 supervised agent execution

This pilot used five separate delegated agents with the lead architect coordinating the handoffs and holding publication authority. The existing branch and draft PR were used for review. Production release and staging deployment were outside the pilot.

| Role | Actual assignment and handoff |
|---|---|
| MCT-01 Product Architect | Inspected Pluribus, simulation and HandLogger position contracts. Delivered AC-1 through AC-5 before implementation, including alias comparison and preservation of original data. |
| MCT-02 Software Engineer | Received the numbered criteria and the independently reproduced defects. Owned application and test edits. |
| MCT-03 QA Engineer | Independently reproduced the baseline defects in an isolated environment and handed them to Engineering. Owned acceptance verification. |
| MCT-04 Integration Engineer | Owned full-suite, syntax, import, compatibility and credential-free verification of the candidate. |
| MCT-05 Release Manager | Reviewed draft PR and release controls. Owned release-readiness recommendations and the MCT-004 proposal. |

## QA defect handoff

QA independently ran `python -m pytest -p no:cacheprovider -q test_position_v241.py test_rev39.py` against `0cb9bb2` in the pinned virtual environment with a temporary home and scrubbed environment. The result was four failures and one pass.

| Defect | Expected | Observed | Reproduction |
|---|---|---|---|
| Six-max standard | UTG in seat 3 with SB/BB in seats 1/2 | LJ in seat 3 | `TestPositions::test_standard` |
| Six-max wrap at seat 5 | UTG in seat 1 with SB/BB in seats 5/6 | LJ in seat 1 | `TestPositions::test_wraparound_sb_at_seat_5` |
| Six-max wrap at seat 6 | UTG in seat 2 with SB/BB in seats 6/1 | LJ in seat 2 | `TestPositions::test_wraparound_sb_at_seat_6` |
| HandLogger snapshot fixture | Seeding an alias supplies an identity that survives snapshot reload and conflict testing | The lookup by the literal alias returned no row and stopped before the round-trip assertions | `TestPersistence::test_roundtrip_and_conflict` |

The shared position discrepancy was grouped as one defect for repair. Both defect areas were handed to Engineering with the Product Architect's criteria.

## Repair and independent retest

| Iteration | Engineering correction | Independent QA retest |
|---|---|---|
| Position baseline, attempt 1 | Adopted canonical UTG for known six-max positions and contextual LJ compatibility. | All three original failures and independent probes of all six blind rotations passed. Ambiguous position inference still returns unknown. |
| Snapshot baseline, attempt 1 | Used the identity returned by the alias-aware seed and expanded assertions for canonical identity, saved hand, room, seat and winning snapshot. | Round-trip and stale-write verification passed with three temporary databases and a fake store. |
| QA-01, attempt 1 | Restored the nine-player fallback after QA reproduced an `IndexError` on the final non-blind, non-button seat in the working candidate. Added a regression across four through nine seats. | Reproduced the original nine-seat probe against the repair and confirmed it completes with the prior labels. No additional repair was required. |

QA independently ran all 167 tests in a credential-free environment. Separate probes covered HandLogger mapping and order at every button position for two through nine players, simulation positions and rendered badges for four through nine, alias compatibility in action order and analysis, and preservation of source positions. Integration independently ran all 167 tests, compiled 107 Python files, and imported eight affected and runtime modules. Its offline verification blocked connection and name-resolution calls and observed zero network attempts.

## Release prerequisites

Keep PR #1 in draft pending human review. A green candidate permits review of the baseline changes. Production readiness requires owner confirmation of the Streamlit source and redeploy behavior, verification of access controls, a staging deployment using isolated data, and rehearsed recovery and rollback. The active HandLogger SQLite path and the standalone Supabase snapshot adapter have separate durability contracts.

## Proposed MCT-004 — Data integrity and recovery

Document each store's ownership, durability promise and backup coverage. Resolve the mismatch between the active HandLogger SQLite path and its sync messaging before promising cloud retention. In isolated staging, establish a reviewed schema baseline and exercise synthetic prior-version data, restart and redeploy retention, stale edits, duplicate predictions, transient sync failure, backup restore, and rollback. Deliver evidence by store and an operator recovery runbook. Review constraints and access policies with the database owner before proposing any live changes.
