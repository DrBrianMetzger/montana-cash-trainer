# Montana Cash Game Trainer — HandLogger Rev 4.2

## Installation
1. In your existing MCT GitHub repository, replace `handlogger.py`, `handlogger_engine.py`, and `mct_handlogger_supabase.py` with the files in this ZIP. Preserve their existing folder locations.
2. Commit changes and allow Streamlit Cloud to redeploy.
3. Keep your existing Supabase database, secrets, and saved sessions. **Do not run the bundled legacy SQL against an existing database.**
4. On mobile, open HandLogger → Edit Seats. Choose a player and tap the S1–S8 seat chips **immediately below the selector**. Repeat for each player without scrolling past the table.
5. The table now appears *below* the seat chips as confirmation. Add new player and Fill NPCs appear below the table, outside the frequent player-assignment loop.
6. Start Logging collapses setup. Dealer/positions is a collapsed optional expander rather than an always-visible D dropdown.

## Changes from Rev 4.1 Corrected
- Moves seat chips above the felt, directly adjacent to player selection.
- Resets the seat chip after an assignment so the same seat can be selected again on the next interaction.
- Moves infrequent add-player/NPC controls beneath the table.
- Collapses the dealer-button dropdown behind an optional expander.
- Retains the existing compact A/R/C action rows, betting sequence logic, board picker, player identities, and Supabase persistence.

## Validation and limitations
- Python syntax compilation passed for all three Python modules.
- A live Streamlit Cloud/mobile and Supabase end-to-end test was **not** performed here.
- This is a targeted UX update, not a rewrite of the betting engine.
