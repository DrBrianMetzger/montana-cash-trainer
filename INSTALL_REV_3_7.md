# MCT HandLogger Rev 3.7 — mobile quick-entry controls

## Install
1. Download and extract the ZIP.
2. In your existing MCT GitHub repository, replace **only** the root `handlogger.py` with `montana-cash-trainer-main/handlogger.py` from this ZIP.
3. Commit and wait for Streamlit to redeploy.
4. Open HandLogger and confirm **Rev 3.7** appears.

## What's new
- **Card picker:** choose PokerCruncher compact rank/suit buttons or GTO+ one-tap 52-card grid. Both use separate flop (3), turn (1), river (1) slots and reject duplicate cards.
- **Betting:** compact **A / R / C / Check / Fold** action selection. Actor selection uses the saved seat/player and optionally a broadcast position such as `+1` or `UTG|S`.
- **Action log colors:** green = bet/raise, blue = call/limp, yellow = all-in, gray = check/fold.
- **Whole dollars:** amount field starts blank, accepts integers without commas, has no artificial high-stakes maximum, and resets after recording. Raises are recorded **to** the entered amount.
- **Betting state:** existing street wager is used to infer call totals, and multiple raises are labeled 3-bet/4-bet/etc. in the displayed log. A reaction cue appears after a re-raise.
- **Hand lifecycle:** save hand then start blank; seating and stack estimates remain in place.

## Important limitations
- The Floptimal-style interaction is a **fast manual recorder**, not yet a full automatic action-order engine. The user selects the next actor; the app does not automatically resolve every action order, blind, straddle, side pot, or reopen rule. The `UTG|S` label is preserved as context, but full straddle wager accounting is not implemented.
- Calls are stored as the current street wager total. Existing contributions and blinds are not fully reconciled; do not treat calculated *additional chips to call* as verified.
- Skipped players are not automatically logged as observed folds. This avoids manufacturing fold statistics.
- The A (all-in) action currently requires a raise-to amount above the outstanding wager; all-in calls below the wager are not yet supported.
- Button seat is optional and is not advanced automatically between hands.
- Streamlit Community Cloud local SQLite is **not persistent**. Export JSON backups. Supabase and cross-module sync are not implemented.
- Android/mobile usability has not been device-tested; check the layout on your phone before relying on it in a live game.

## Files
- `montana-cash-trainer-main/handlogger.py` — drop-in replacement module.
- `test_rev37.py` — regression checks (requires Streamlit installed).
