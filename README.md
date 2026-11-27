# MCT Pluribus Visual Table v2.0

Adds the same green oval table, large seat circles, hero cards, community cards, and red chip-stack bet markers to Pluribus Decision Lab v1.9.

## Install without command line
1. Download and unzip.
2. In your MCT GitHub repository, upload the new `pluribus_table.py`.
3. Replace the existing `pluribus_trainer.py` with the included version.
4. Commit. Streamlit Cloud will redeploy.
5. Open Pluribus Decision Lab. Turn on **Show visual poker table**, **Seat circles**, and **Bet chips** (on by default).

Do not replace `table_ui.py`, `app.py`, or the dashboard: they are unchanged.

## Accuracy and limitations
- Seat circles are numbered 1–6, **not** UTG/HJ/CO/BTN. The source's seat order does not by itself verify positions. This avoids teaching incorrect positions.
- Hole cards of non-Pluribus players are hidden, even if recorded in PHH.
- Table shows the board, actions, pot and stacks *before* the Pluribus decision, not after.
- Latest bet chip represents the incremental chips of the latest raise or bet, reconstructed from PHH `cbr` actions. PHH actions may use variant-specific accounting; use these figures as indicative until validated against complete reference hands.
- Does not alter the scoring, import, dashboard, or saved database.
- No new dependencies.

Run `python -m unittest test_pluribus_table -v` to check the state reconstruction basics.
