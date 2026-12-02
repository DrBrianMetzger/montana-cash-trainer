# MCT-002 test baseline

## Revision and environment

GitHub `main` was `974688666373cb9551a6b3643bb01d0fd7f50b40` when implementation began. It was identical to the MCT-001 assessment revision. The unchanged source and feature branch were tested with Python 3.12.14, Streamlit 1.68.0 and pytest 9.0.2 in an isolated virtual environment with a temporary home and scrubbed process environment. The AppTests explicitly disable configured Supabase, block urllib HTTP calls, and use temporary SQLite stores. The HandLogger case also exercises the app's default seeded roster while creating a synthetic test player and hand.

| Suite | Collected and selected | Passed | Failed | Skipped | Collection errors |
|---|---:|---:|---:|---:|---:|
| Unchanged source at `9746886` | 149 | 144 | 5 | 0 | 0 |
| Feature branch, full suite | 155 | 151 | 4 | 0 | 0 |
| Feature branch, legacy regression selection | 152 | 148 | 4 | 0 | 0 |
| Feature branch, AppTest selection | 3 | 3 | 0 | 0 | 0 |

The split runs collect the same 155 test items and deselect the other suite. Local commands are in [Development workflow](DEVELOPMENT_WORKFLOW.md). CI produces separate JUnit and collection artifacts. The regression step intentionally reports failure while the existing issues are unresolved.

## Existing failures

| Test | Unchanged source | Feature branch |
|---|---|---|
| `test_foundation.py::test_db_roundtrip` | The legacy tests overwrote the real `streamlit` module with a stub lacking `secrets`. | Passes after fixing test isolation. Application persistence code and test assertions are unchanged. |
| `test_position_v241.py::TestPositions::test_standard` and both `test_wraparound_sb_at_seat_*` cases | Expected `UTG` for the six-max first position, while the implementation returned `LJ`. | Same three failures. Resolve the naming contract with Product and QA. |
| `test_rev39.py::TestPersistence::test_roundtrip_and_conflict` | The lookup by the literal seeded name returns no row. The test stops before verifying the stale-write condition. | Same failure. Verify fixture identity and the expected canonical name before changing the test or adapter. |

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

## Suggested MCT-003 assignment

Make the required PR suite green by resolving the six-max position contract and the HandLogger snapshot test failure on a focused branch. In parallel with the defect investigation, have owners confirm runtime persistence and establish a synthetic staging schema baseline. Enable required branch checks after a repeatable green run on GitHub.
