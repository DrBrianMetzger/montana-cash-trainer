# Montana Cash Game Trainer — Pluribus v2.8 Betting Context

Built against the uploaded v2.7.1 Hand Selection Fix `pluribus_trainer.py`, and the v2.6 green-table `pluribus_table.py`.

## Upload these three files to the root of your existing GitHub repository

1. `pluribus_trainer.py` — replaces existing file; retains adaptive logic, hand selection, scorecard and expandable history.
2. `pluribus_table.py` — replaces existing file; keeps the green oval and six-max seats, adds chip labels for all current-street bettors rather than only last aggressor, changes UTG to LJ.
3. `pluribus_action_context.py` — new file; reconstructs all previous action from PHH data and displays street-by-street recap, action order and sizes.

Do **not** replace `app.py`, `pluribus_adaptive.py`, `pluribus_library.py`, `pluribus_metrics.py` or your GitHub Action. They remain as-is.

## Install (no terminal required)

Open your GitHub repository in the browser. For each file above, open the existing file and choose Edit → replace contents → Commit changes, or use Add file → Upload files and overwrite the existing files. Upload all three in one commit when possible. Streamlit Community Cloud redeploys from GitHub automatically.

## Behavior

- Previous streets appear as separate compact lines above the table, including raises/calls/checks/folds.
- `Eddie opens to 2 BB → Joe 3-bets to 8 BB` is visible without opening the hand history.
- Flop/turn/river initial bets show percentage of the pot **before** the wager.
- A new street shows `No action yet on turn`, not `No voluntary actions yet`.
- When first to act postflop, the recap shows the number of opponents still to act.
- All live contributors' current-street chips are shown, not only the last aggressor.
- The original hand history expander remains and now differentiates check from call.
- No future action or opponents' hidden cards are revealed.

## Known limits

- This is a deterministic PHH hand-history reconstruction, **not** a solver or AI strategy engine.
- Raise percentages are not treated as ordinary bet percentages; raises display target BB and additional amount.
- Six-max position labels are inferred only when blind order and action order agree.
- Indexed position filters still query the existing index value `UTG` internally, while displaying `LJ` to the user.
- PHH may include atypical hands, so inspect unusual bet sequences against raw history.

## Test

`python -m unittest test_action_context.py` — 3 passing tests for 3-bet display, first-to-act turn, and flop bet percentage.
