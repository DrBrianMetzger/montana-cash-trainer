# MCT bet chips update

Replace `table_ui.py` in your GitHub repository with the file included here, then commit. Streamlit will redeploy.

- Preserves colored position circles.
- Adds a **Show bet chips** toggle (enabled by default).
- Displays a three-chip stack and exact dollar amount on the felt in front of the player making the bet.
- Currently marks the UTG $15 open in the short-stack scenario and Lisa's $24 flop bet in the top-pair scenario.
- Scenarios without a defined current bettor do not display chips.
- This is a visual training aid, not a live betting engine. The underlying scenarios are unchanged.

To add a bet to future scenarios, include `bettor` (seat position string, e.g. `UTG` or `BB`) and `bet_amount` (numeric) in its scenario dictionary. Note that the original short-stack scenario narrative says the hero is in the cutoff while the fixed table shows hero on BTN; this existing mismatch is not corrected by the visual update.
