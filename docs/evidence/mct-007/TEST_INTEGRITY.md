# MCT-007 independent browser test integrity review

Independent QA reviewed the exact Revision 2 comparison from approved development baseline `dbcdf52fb6b35f25aa2b005c86f0de2e7b9d0ca9` to repaired candidate `b4c947fa2e18e41d08acc3680881d8e45a20b5ec`. The initial MCT-007 baseline `25758818140732b66146df5c1c7eef6dadd66704` contains the same original browser test blob. QA verified that all nine original browser cases and their functional outcomes are covered. The necessary flow changes affect B-05 and B-06. The checked-in browser job additionally collects six Revision 2 cases. [Exact comparison](https://github.com/DrBrianMetzger/montana-cash-trainer/compare/dbcdf52fb6b35f25aa2b005c86f0de2e7b9d0ca9...b4c947fa2e18e41d08acc3680881d8e45a20b5ec)

## Reviewed file identities

| Path | Original Git blob | Repaired Git blob |
|---|---|---|
| `tests/browser_acceptance.py` | `003b4a7bfc5fdf3eb3abce58270e79f36ca1b8e4` | `895de456fca05b1a73927049cc965c01e56ab7a0` |
| `tests/browser_handlogger_revision2.py` | Added for Revision 2 | `e4d095d6bbbf35dbf765638874ec59f95378b319` |
| `.github/workflows/pr-validation.yml` | `4036892a352aac94dc7bbce7531fd88b54c097cb` | `4036892a352aac94dc7bbce7531fd88b54c097cb` |

The reviewed full-index, color-free single-file diff for `tests/browser_acceptance.py` has SHA-256 `4de5b3da4f4263e2c4b57d884f569dbb44e0f28f1a04b2384dcc415fae29e1a0`, computed with the command below. The protected-path comparison shows one existing test edit and three test additions. The GitHub workflow, CI and test configuration, fixtures, and existing repository test files are byte-identical across this comparison. [Original browser test](https://github.com/DrBrianMetzger/montana-cash-trainer/blob/dbcdf52fb6b35f25aa2b005c86f0de2e7b9d0ca9/tests/browser_acceptance.py) · [Repaired browser test](https://github.com/DrBrianMetzger/montana-cash-trainer/blob/b4c947fa2e18e41d08acc3680881d8e45a20b5ec/tests/browser_acceptance.py) · [Revision 2 browser tests](https://github.com/DrBrianMetzger/montana-cash-trainer/blob/b4c947fa2e18e41d08acc3680881d8e45a20b5ec/tests/browser_handlogger_revision2.py)

```sh
git diff --no-color --full-index dbcdf52fb6b35f25aa2b005c86f0de2e7b9d0ca9 b4c947fa2e18e41d08acc3680881d8e45a20b5ec -- tests/browser_acceptance.py | sha256sum
```

## Assertion and behavior comparison

| Scenario | How the original outcome stays covered |
|---|---|
| B-01, B-02, B-08 | The navigation test is unchanged. It checks the exact staging candidate, unobscured startup title and banner, navigation to Adaptive Drills and back, and access to the High Stakes decision controls. |
| B-03, B-04 | The exact search and seat reset assertions are unchanged. The browser still selects Ada QA, assigns and reassigns S1 to Bo QA, confirms the seat control clears, and assigns Cy QA to S2. |
| B-05 | Original test selected A♠, K♦, 2♥ before advancing the street. Revision 2 requires future board controls absent during preflop, so the same three picks occur immediately after the unchanged assertion that Flop is active. The rank-selection assertion, exact committed card name, ordered board assertion and persisted `['As', 'Kd', '2h']` assertion all remain. The suit locator matches the new rank-and-suit accessible names. |
| B-06 | The exact button locators now require `Raise` and `Call` within the betting group. The test still verifies enabled Raise, one then two action rows, Bo QA’s 2-bet, Cy QA’s call, advancement to Flop, and the same player-specific actions in preview and exported JSON. The old single-letter visual defect note was removed after the labels changed. |
| B-07 | Save, backup extraction, seat-change audit, process restart, stable record comparison, structured event comparison and reopened note assertions are unchanged. |
| B-09 | The Pluribus test is unchanged. It still checks answer concealment, reveal, deterministic scoring and the exact two persisted predictions. |

A Python AST comparison of the original and repaired `test_handlogger` and `enter_card` functions found equal multisets of Python `assert` statements and Playwright `expect` calls. The selector assignments and their changed click order were separately reviewed in the source diff. The only other change to an existing function is a conditional room suffix on server logs, used by the six added cases. Screenshot-reference comparison, browser diagnostics, viewport values, network isolation, readiness waits and exact-candidate assertions remain intact. The six added cases exercise both betting modes at 1440 × 900, 390 × 844 and 360 × 800, including preflop board exclusion, progressive street controls and accessibility and geometry checks.

## Exact local evidence and remaining gate

- The original `dbcdf52` clean-checkout browser evidence recorded all 27 criterion and viewport results passing across the nine original cases.
- The exact `b4c947f` clean checkout passed all 270 repository tests, the nine original browser cases, all six Revision 2 matrix cases, and all three committed supplemental browser cases. The supplemental cases cover Online High Stakes roster assignment, NPC fill and seat management, and correction replay and confirmation. Two navigation cases and two desktop matrix cases hit the five-second initial widget-readiness limit while runs overlapped. Those same four cases passed serially at the exact SHA with the checked-in timeouts and assertions. Original and retry JUnit evidence was retained. [Exact local QA and screenshots](RELEASE_REVIEW.md)
- This review records semantic test preservation for the exact browser blob transition. The existing orchestration integrity gate applies a structural prohibition to edits of preexisting test paths. Exact GitHub CI remained unreported for the repaired candidate when QA checked the draft PR. [Structural check source](https://github.com/DrBrianMetzger/montana-cash-trainer/blob/b4c947fa2e18e41d08acc3680881d8e45a20b5ec/orchestration/github.py#L201) · [Draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks)
