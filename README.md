# MCT Pluribus Decision Lab v1.9

## Install in GitHub (no terminal)
1. Back up existing `app.py` and `pluribus_trainer.py`.
2. Upload/replace `app.py` and `pluribus_trainer.py` from this ZIP.
3. Add `pluribus_metrics.py` and `pluribus_dashboard.py` to the repository root.
4. Commit and wait for Streamlit to redeploy.
5. Open **Pluribus Decision Lab** and **Pluribus Dashboard** in the sidebar.

The included `app.py` is based on the previously supplied MCT v1.8 app, not a live checkout of your GitHub repository. If your app.py has changed, merge only the new imports, sidebar entries and page routing. The update does not change your table_ui.py position-circle/chip graphics.

## Included functionality
- PHH/ZIP upload, single-hand GitHub fetching, action prediction and confidence (1–5).
- Replay earlier actions before the decision; hidden opponents' hole cards remain hidden.
- Save predictions and confidence through existing TrainingDB tables.
- Dashboard: action agreement, street breakdown, recorded-action breakdown, confidence calibration and weak-street suggestion.
- JSON export of prediction records; older records lacking confidence still display.

## Boundaries
- Bundled example PHH snippets were not reverified against live upstream dataset in this build.
- PHH combines check/call and bet/raise. Options are prediction categories, not verified legal action lists.
- Recorded Pluribus actions are not solver EVs, equilibrium frequencies or a measure of cash-game profitability.
- Does not bulk import all 10,000 hands, build a full graphical six-max replay, or perform node locking.
- Streamlit Community Cloud local SQLite may be ephemeral. Use existing database backup.
- No additional third-party packages beyond existing Streamlit app dependencies.

## Tests
`python -m unittest test_pluribus_v19 -v`
