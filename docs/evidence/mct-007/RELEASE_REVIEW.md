# MCT-007 Revision 2 release review

**Hold release.** This independent, delegated Release Manager review is scoped to `b4c947fa2e18e41d08acc3680881d8e45a20b5ec`. The formal re-QA handoff is recorded as blocked on exact CI after one repair. The orchestrated Integration and Release Manager stages remain gated. [Draft PR #1](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1) · [Candidate commit](https://github.com/DrBrianMetzger/montana-cash-trainer/commit/b4c947fa2e18e41d08acc3680881d8e45a20b5ec)

## Recovery and verification history

The original MCT-007 orchestration history remains unrecovered. The Product Owner authorized `MCT-007-RECOVERY-R2` as the single active continuity record for MCT-007 because the existing review intake was unavailable in the checked sources. On December 2, 2026, the Product Owner approved all eight consolidated Revision 2 criteria. The recovered workflow has fresh Product Architect, Engineering and independent QA handoffs. Its development baseline was `dbcdf52fb6b35f25aa2b005c86f0de2e7b9d0ca9`, which contained 253 repository tests and nine Playwright tests.

Independent QA found two defects at `c27ac823f41650892df5fd02ba88000ba3e11427`. Under AC-06, widgets obscured the betting and board headings, and a narrow suit label was clipped. Under AC-08, the committed correction scenario could skip the compatible-action confirmation and time out. A single Engineering repair separated the headings from the overlapping controls, fit the suit names, and made the correction scenario wait for the expected state and check the discarded action. [Repair commit](https://github.com/DrBrianMetzger/montana-cash-trainer/commit/b4c947fa2e18e41d08acc3680881d8e45a20b5ec) · [Initial mobile actions](repair-1/LiveHighStakes-390x844-action.png) · [Initial mobile picker](repair-1/LiveHighStakes-390x844-picker.png) · [Initial desktop picker](repair-1/LiveHighStakes-1440x900-picker.png)

## Independent verification of the repaired candidate

Independent QA verified the exact commit with Python 3.12.14 and Chromium 159.0.8154.6. The local repository suite passed 270 tests, including 253 retained cases. All nine retained browser regressions, six Revision 2 room and viewport cases, and three committed supplemental browser cases passed across the recorded runs. In concurrent runs, four cases hit the five-second widget-readiness limit. All four passed serially at the same SHA with the same assertions and timeouts.

| Criterion | Disposition | Verified behavior |
|---|---|---|
| AC-01 | Pass | Live and Online High Stakes and Montana seat assignment cleared selection and rejected duplicates without moving either player. |
| AC-02 | Pass | Eight- and nine-seat setups, emptying and reassigning, repeated NPC fill, preserved stack, and an eligible roster too short to fill the table. |
| AC-03 | Pass | The shared picker met the rank and suit row limits. All names and colors fit, and duplicate rejection, clearing, replacement, and full-deck selection worked. |
| AC-04 | Pass | Board entry stayed hidden preflop and revealed three, four, and five slots in order. Prior actions and notes were preserved, including the incomplete-hand case. |
| AC-05 | Pass | Both modes had descriptive controls and keyboard navigation. The checked-in replay case verified compatible continuation, indexed discard preview, cancel and confirmation. Existing cap, ordering and inferred-fold regressions passed. |
| AC-06 | Pass | Betting and Board headings passed hit testing. All suit captions fit. All six combinations passed horizontal overflow, felt and action visibility, Save overlap and recap clipping checks. |
| AC-07 | Pass | Both modes preserved stable identities, ordered cards and actions, amounts, notes, and observed, unknown and inferred hole-card observations across fresh browser connections and restarts. Repository tests covered backups, retries and mixed-version reads. |
| AC-08 | Blocked | Independent exact-candidate local verification and repair retests passed. GitHub has no successful exact-head run. Integration and hosted staging remain open. |

Independent local Integration also passed 40 scoped checks on the repaired commit, covering cross-room acceptance, HandLogger persistence, card observations, action behavior and staging isolation. The repository diff contains no database migration.

## Layout measurements

Distances are in CSS pixels. The baseline felt was visible only during table setup. The logging-mode baseline therefore has no felt anchor or simultaneous table/control measurement. The equivalent Save comparison starts at the betting group after two actions, the first board card and draft notes. The full draft includes all five board cards plus an expanded hole-card panel. Browser toolbar bounds are included when assessing visible height.

| Room | Viewport | Betting height before → after | Felt-to-action gap | Visible betting | Residual action scroll | Horizontal overflow | Rank rows before → after | Suit rows before → after | Matched Save from betting before → after | Matched Save from felt | Full Save from felt |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Montana (Helena) | 360 × 800 | 428.66 → 137.56 | 18.19 | 100% | 0 | 0 | 2 → 2 | 4 → 1 | 0 → 0 | 165 | 402 |
| Montana (Helena) | 390 × 844 | 428.66 → 137.56 | 18.19 | 100% | 0 | 0 | 2 → 1 | 4 → 1 | 0 → 0 | 121 | 358 |
| Live High Stakes | 360 × 800 | 428.66 → 137.56 | 2.19 | 100% | 0 | 0 | 2 → 2 | 4 → 1 | 0 → 0 | 149 | 386 |
| Live High Stakes | 390 × 844 | 428.66 → 137.56 | 2.19 | 100% | 0 | 0 | 2 → 1 | 4 → 1 | 0 → 0 | 105 | 342 |
| Montana (Helena) | 1440 × 900 | 245.72 → 137.56 | 18.19 | 100% | 0 | 0 | 1 → 1 | 1 → 1 | 0 → 0 | 13 | 149 |
| Live High Stakes | 1440 × 900 | 245.72 → 137.56 | 2.19 | 100% | 0 | 0 | 1 → 1 | 1 → 1 | 0 → 0 | 0 | 133 |

## Before and after screenshots

The captures use synthetic fixtures. [Baseline measurements](before/measurements.json) · [Candidate measurements](after/measurements.json)

| Room | Viewport | Before | After |
|---|---|---|---|
| Montana (Helena) | 1440 × 900 | [Action](before/Helena-1440x900-action.png) · [Picker](before/Helena-1440x900-picker.png) · [Save](before/Helena-1440x900-save.png) | [Action](after/Helena-1440x900-action.png) · [Picker](after/Helena-1440x900-picker.png) · [Save](after/Helena-1440x900-save.png) |
| Montana (Helena) | 390 × 844 | [Action](before/Helena-390x844-action.png) · [Picker](before/Helena-390x844-picker.png) · [Save](before/Helena-390x844-save.png) | [Action](after/Helena-390x844-action.png) · [Picker](after/Helena-390x844-picker.png) · [Save](after/Helena-390x844-save.png) |
| Montana (Helena) | 360 × 800 | [Action](before/Helena-360x800-action.png) · [Picker](before/Helena-360x800-picker.png) · [Save](before/Helena-360x800-save.png) | [Action](after/Helena-360x800-action.png) · [Picker](after/Helena-360x800-picker.png) · [Save](after/Helena-360x800-save.png) |
| Live High Stakes | 1440 × 900 | [Action](before/LiveHighStakes-1440x900-action.png) · [Picker](before/LiveHighStakes-1440x900-picker.png) · [Save](before/LiveHighStakes-1440x900-save.png) | [Action](after/LiveHighStakes-1440x900-action.png) · [Picker](after/LiveHighStakes-1440x900-picker.png) · [Save](after/LiveHighStakes-1440x900-save.png) |
| Live High Stakes | 390 × 844 | [Action](before/LiveHighStakes-390x844-action.png) · [Picker](before/LiveHighStakes-390x844-picker.png) · [Save](before/LiveHighStakes-390x844-save.png) | [Action](after/LiveHighStakes-390x844-action.png) · [Picker](after/LiveHighStakes-390x844-picker.png) · [Save](after/LiveHighStakes-390x844-save.png) |
| Live High Stakes | 360 × 800 | [Action](before/LiveHighStakes-360x800-action.png) · [Picker](before/LiveHighStakes-360x800-picker.png) · [Save](before/LiveHighStakes-360x800-save.png) | [Action](after/LiveHighStakes-360x800-action.png) · [Picker](after/LiveHighStakes-360x800-picker.png) · [Save](after/LiveHighStakes-360x800-save.png) |

## Open release gates

- **Exact GitHub CI.** Draft PR #1 points to the reviewed SHA. GitHub exposes no pull-request validation run for that SHA after both branch synchronization and a close/reopen of the same draft PR. The active, unchanged workflow accepts the default pull-request events, including reopening. The PR timeline confirmed the reopen at the same head. The available credential received HTTP 403 reading repository Actions permissions, so the absence of a run is confirmed while the cause remains unclassified. An Actions administrator must check repository and organization policy and event delivery. The existing workflow has no manual dispatch and runs 15 browser cases; the three supplemental browser cases passed separately at the same SHA. [GitHub Actions](https://github.com/DrBrianMetzger/montana-cash-trainer/actions/workflows/pr-validation.yml)
- **Orchestration CI verification.** The strict structural check rejects the required selector and navigation changes in the existing browser test file. A dedicated GitHub read identity is also unavailable. The Product Owner authorized the necessary navigation and locator changes. Independent QA verified functional intent. An exact baseline, candidate, file and patch-bound check passed, with all other protected paths checked by the standard verifier. The default repository gate remains in force. Both decisions were recorded in the existing recovery audit. [Independent integrity review](TEST_INTEGRITY.md)
- **Integration and hosted staging.** The recovered assignment requires hosted staging. Isolated local browser verification can inform Integration. Hosted staging evidence and its separate decision remain pending.
- **Visual references and final approval.** The screenshots support functional review. Reference-image approval remains a separate decision. Exact-candidate release approval remains pending.

The workflow was exported and validated after the blocked QA handoff. The encrypted checkpoint is staged in the private execution workspace. Durable transfer and a separate-session restore of this assignment remain unverified.

## Operator review

[Compact visual review](VISUAL_REVIEW.md) · [Exact checkpoint transfer](CHECKPOINT_TRANSFER.md) · [Isolated hosted staging procedure](STAGING.md)
