# Montana Cash Game Trainer — Pluribus v2.9 Coaching & Dashboard

## Upload these four files to the ROOT of your existing GitHub repository

1. `pluribus_trainer.py` — replaces existing v2.8 trainer. Keeps green table, action recap, random/targeted/adaptive modes, scoring, and hand-history replay. Adds decision-specific coaching links in **Review strategic context**. Excludes non-betting/showdown PHH records from prediction decisions.
2. `pluribus_dashboard.py` — replaces existing dashboard. Adds **Review a recorded decision** selector and button that loads the exact public PHH hand on demand. Requires at least 20 observations before a directional error-pattern claim.
3. `pluribus_metrics.py` — replaces existing metrics. Suppresses premature leak conclusions and preserves legacy unkeyed rows rather than silently discarding them.
4. `pluribus_coaching.py` — NEW module. Shows cards, board, pot, call amount, previous street-by-street action, pot odds where applicable, conditional poker theory, and a separately labeled Helena exploitative hypothesis.

**Do not replace** your `app.py`, `pluribus_table.py`, `pluribus_action_context.py`, `pluribus_library.py`, `pluribus_adaptive.py`, index, or GitHub Action. Your existing app sidebar must already expose Pluribus Decision Dashboard. If not, the dashboard needs a navigation entry in app.py.

## Installation without a terminal

Open your existing GitHub repository > Add file > Upload files. Upload the four Python files at repository root and commit to main. If GitHub does not overwrite existing files through upload, open each existing file > pencil/Edit > replace contents > Commit. New module `pluribus_coaching.py` can be uploaded normally. Streamlit Community Cloud should redeploy automatically.

## Design / limitations

- Coaching is deterministic, source-grounded teaching guidance; **not** a live solver, EV calculation, GTO frequency, or Pluribus internal reasoning.
- Helena assumptions (underbluff, value-heavy bets/calls) are explicitly hypothetical, not measured population statistics.
- Decision coaching fetches only selected public Pluribus hands. Older database rows without a recoverable PHH path/action index cannot be deep-linked, but new session records can.
- Historical scorecard still measures agreement with observed Pluribus actions, not poker correctness.
- Streamlit Community Cloud persistence still depends on your current database/backup arrangement.
- **No live cloud deployment was performed**; Python syntax checks and local pure-function tests passed. Test end-to-end in Streamlit after commit.

## Test cases

`python -m unittest test_coaching.py` — verifies non-decision PHH exclusion, no future action in coaching, and Helena assumption label. (Optional; test file included.)
