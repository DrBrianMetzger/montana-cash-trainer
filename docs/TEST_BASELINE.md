# MCT test baseline

## Current baseline — MCT-006

The exact starting commit `9236d98` supplied 196 repository tests and nine Playwright tests. The pilot adds 42 offline orchestration tests covering leased execution, recovery, structured contracts, actor and approval gates, synthetic repair routing, audit views, and read-only GitHub verification.

| Suite | Selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Default repository suite | 238 | 238 | 0 | 0 | 0 |
| Regression selection | 234 | 234 | 0 | 0 | 0 |
| Offline AppTest selection | 4 | 4 | 0 | 0 | 0 |

The repository and Playwright evidence for the published candidate are in [exact-head draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks). The [agent report](MCT-006_AGENT_EXECUTION.md) separates the real delegated requirements handoff from the simulated role outputs in automated tests. Hosted staging, live Supabase recovery and production release remain separately authorized gates.

## Historical baseline — MCT-005

The exact starting commit `996996d` passed all 182 repository tests. The candidate adds 14 staging tests for deterministic initialization, clean restart, startup identity, blocked shared credentials, redirect and network boundaries, and migration command validation. The existing four AppTests remain in the default suite.

| Suite | Selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Default repository suite | 196 | 196 | 0 | 0 | 0 |
| Regression selection | 192 | 192 | 0 | 0 | 0 |
| Offline AppTest selection | 4 | 4 | 0 | 0 | 0 |

The separate Playwright suite and screenshots are published by exact-head [draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks). See [Development workflow](DEVELOPMENT_WORKFLOW.md) for the browser command and [Design standards](DESIGN_STANDARDS.md) for the criteria. Independent screenshot interpretation and product approval are separate from the functional browser result.

The HandLogger fake snapshot, stable IDs, duplicate prevention, stale-write checks and transactional backup restore remain covered by the MCT-004 regression suite. The MCT-005 browser flow reopens a saved hand after restarting the local Streamlit process with the same temporary directory. Hosted restart, redeployment and remote recovery require the isolated environment specified in [MCT-005 provisioning](MCT-005_STAGING_PLAN.md).

## Historical baseline — MCT-004

MCT-004 started from `f759982` with 167 passing tests. The pinned runtime is unchanged. The candidate adds nine TrainingDB backup and restore cases and six HandLogger snapshot cases, including a Streamlit AppTest for draft recovery after an ambiguous remote save.

| Suite | Selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Full suite | 182 | 182 | 0 | 0 | 0 |
| Regression selection | 178 | 178 | 0 | 0 | 0 |
| Offline AppTest selection | 4 | 4 | 0 | 0 | 0 |

The candidate passed a suite using an isolated home, temporary databases and synthetic records. Independent QA ran eight additional probes with outbound networking blocked. The tests cover a local reopen and fake-remote recovery into a fresh working SQLite database. Live staging and redeployment are pending MCT-005. See [MCT-004 execution](MCT-004_AGENT_EXECUTION.md) and [exact-head PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks).

## Historical baseline — MCT-003

The candidate builds on `0cb9bb2` on `mct-002-development-foundation`. The pinned environment is Python 3.12.14, Streamlit 1.68.0 and pytest 9.0.2. Run the isolated commands in [Development workflow](DEVELOPMENT_WORKFLOW.md).

| Suite | Selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Full suite | 167 | 167 | 0 | 0 | 0 |
| Regression selection | 164 | 164 | 0 | 0 | 0 |
| Offline AppTest selection | 3 | 3 | 0 | 0 | 0 |

The position cases now agree with the existing six-max index convention. Twelve added cases cover alias comparisons, action order, ambiguity, source preservation and simulated table sizes. The HandLogger fixture still seeds the legacy alias and now checks the canonical name, stable player and hand IDs, room and seat restoration, and stale-write rejection against the winning fake snapshot. It exercises no production endpoint.

See [Position mapping](POSITION_MAPPING.md), [Agent execution](MCT-003_AGENT_EXECUTION.md), and the [draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks) for the exact remote candidate.

## Historical baseline — MCT-002

### Revision and environment

GitHub `main` was `974688666373cb9551a6b3643bb01d0fd7f50b40` when implementation began. It was identical to the MCT-001 assessment revision. The unchanged source and feature branch were tested with Python 3.12.14, Streamlit 1.68.0 and pytest 9.0.2 in an isolated virtual environment with a temporary home and scrubbed process environment. The AppTests explicitly disable configured Supabase, block urllib HTTP calls, and use temporary SQLite stores. The HandLogger case also exercises the app's default seeded roster while creating a synthetic test player and hand.

| Suite | Collected and selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Unchanged source at `9746886` | 149 | 144 | 5 | 0 | 0 |
| Feature branch, full suite | 155 | 151 | 4 | 0 | 0 |
| Feature branch, legacy regression selection | 152 | 148 | 4 | 0 | 0 |
| Feature branch, AppTest selection | 3 | 3 | 0 | 0 | 0 |

The split runs collect the same 155 test items and deselect the other suite. Local commands are in [Development workflow](DEVELOPMENT_WORKFLOW.md). CI produces separate JUnit and collection artifacts. At MCT-002 the regression step reported the existing failures listed below.

### Historical failures

| Test | Unchanged source | Feature branch |
|---|---|---|
| `test_foundation.py::test_db_roundtrip` | The legacy tests overwrote the real `streamlit` module with a stub lacking `secrets`. | Passes after fixing test isolation. Application persistence code and test assertions are unchanged. |
| `test_position_v241.py::TestPositions::test_standard` and both `test_wraparound_sb_at_seat_*` cases | Expected `UTG` for the six-max first position, while the implementation returned `LJ`. | Same three failures at MCT-002. Resolved in MCT-003 by using canonical UTG for known six-max positions. |
| `test_rev39.py::TestPersistence::test_roundtrip_and_conflict` | The lookup by the literal seeded name returns no row. The test stops before verifying the stale-write condition. | Same failure at MCT-002. Resolved in MCT-003 by verifying the canonical identity returned by the alias-aware seed. |

## Inventory and harness findings

The 41 legacy files cover practice, simulation and bots, HandLogger, Helena rules and drills, Pluribus and its datasets, High Stakes, solver, and review. They contain 108 named class test methods and 41 named module functions on the original revision. Before MCT-002 the application manifest omitted the pytest dependency used by the tests. Some tests provide Streamlit stubs. The real dependency is now installed and preloaded for pytest collection.

The three revision scripts `test_rev34.py`, `test_rev35.py`, and `test_rev37.py` ran nearly identical assertions at import time and replaced the global Streamlit module. All original assertions now execute as three named cases. They remain duplicate coverage pending deliberate consolidation. `test_end_hand_flow.py` inspects source strings and overlaps conceptually with the new behavioral Pluribus test. Keep it until QA reviews whether it still guards separate behavior. `test_rev39.py` covers the standalone snapshot adapter and does not establish that the active app uses it.

## Initial acceptance evidence

| Scenario | Observed result |
|---|---|
| Startup and navigation | The app opens HandLogger and routes to High Stakes without a Streamlit exception. |
| HandLogger selection, save and reopen | A synthetic player is selected and assigned to S1 through the native seat control. A synthetic hand is saved and appears in the library of a fresh app session against the same temporary database. |
| Pluribus prediction and reveal | A synthetic two-decision hand does not show a scorecard before the final prediction. It then shows both matches and persists one local row per decision across a rerun. |

Browser automation remains necessary for mobile sizing and overflow, touch and keyboard interaction, visual card and felt rendering, and native upload/download behavior. A separate staging contract suite is needed for live Supabase behavior and retention across host restarts or deployments.
