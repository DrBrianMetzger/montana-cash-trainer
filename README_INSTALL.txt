MCT HandLogger Rev 3.2 — MOBILE-FIRST LIVE CASH LOGGER

INSTALL (GitHub + Streamlit Community Cloud)
1. Extract this ZIP.
2. In your existing MCT GitHub repository, upload/replace ONLY handlogger.py.
3. Commit the change and wait for Streamlit to redeploy.
4. Open HandLogger. The heading should say Rev 3.2.
5. Choose Cat's Paw, select a player from the roster, tap a seat, repeat.
6. Press Start Logging to hide the roster. The compact table stays above Quick hand notes.

WHAT CHANGED
- Compact 8-seat table by default; 9th seat optional during setup.
- Seat 1 at bottom-left, numbers increase clockwise around the table.
- Live dealer fixed at bottom center. No moving dealer-button controls.
- No oversized decorative oval and no four-across Streamlit seat row.
- Player and approximate stack on each occupied Montana seat.
- Tap a seat to edit stack, mark bust, or empty; Edit table to replace a player.
- Named position anchor (e.g., Logan UTG) infers button and other positions
  per hand from the occupied seat order. Never assumes button advances between notes.
- 6-, 7-, 8-, 9-handed position taxonomy retained.
- High Stakes room separation and NPCs retained; stacks not required.
- Hand library, study index, and JSON backup retained.

IMPORTANT
- The CSS is designed for mobile but actual phone-browser rendering has not
  been verified. Please send a screenshot if any seats overflow.
- Do not rely on local SQLite for long-term persistence on Streamlit Community
  Cloud. Export JSON backups frequently. Supabase sync is not implemented.
- The parser is conservative and incomplete hands are acceptable. It does not
  invent folds or action observations that were not entered.
- Position inference assumes the numbered seats advance clockwise in the
  physical room; verify this against your actual Cat's Paw seating.
- No app.py change is required if your existing app.py calls render_handlogger().

RUN TESTS LOCALLY (optional)
python -m unittest discover -p 'test*.py' -v
