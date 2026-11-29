MCT HandLogger Rev 1.0 — installation
=====================================

WHAT IS INCLUDED
- handlogger.py: standalone Streamlit module, nine seats, 4 room/source options,
  room-prioritized player registry, new player creation, typed shorthand parser,
  hand review/save, JSON backup/export.
- app.py: updated copy of the last MCT app.py found in the LeakExploitFinder 1.1
  package, with HandLogger first and LeakExploitFinder second, CASH LABS grouping.
- test_handlogger.py: basic automated tests.

IMPORTANT BEFORE UPLOADING
The bundled app.py was reconstructed from the MCT LeakExploitFinder 1.1 package
available in this project workspace. If your GitHub app.py has changed since then,
DO NOT overwrite it. Instead use the integration instructions below.

SAFEST GITHUB INTEGRATION (recommended)
1. Open your MCT GitHub repository.
2. Click Add file > Upload files; upload ONLY handlogger.py to repository root.
3. Open your current app.py in GitHub and click Edit (pencil).
4. Add near other imports:
      from handlogger import render_handlogger
5. Put 'HandLogger' first and 'LeakExploitFinder 1.1' second in the existing
   sections/navigation list; group existing labs as desired.
6. Add this branch BEFORE all existing page branches:
      if page == 'HandLogger':
          render_handlogger()
      elif page == 'Mastery & Hand Histories':
          ...  # preserve existing body
   Replace existing first `if page == ...` with `elif` as shown.
7. Commit changes; Streamlit will redeploy automatically.
8. Open HandLogger; create a test player, assign a seat, parse and save a hand.
9. Download JSON backup before exiting or relying on stored hands.

DATA STORAGE / INTEGRATION LIMITATION
HandLogger Rev 1.0 stores to data/handlogger.sqlite3. This is NOT durable on
Streamlit Community Cloud: restarts/redeploys can lose the database. JSON export
is available. This release DOES NOT yet write to existing Supabase tables and
DOES NOT yet automatically update LeakExploitFinder. It creates structured hand
records suitable for the subsequent integration. Do not rely on the demo as your
sole long-term hand archive until persistent Supabase sync is implemented.

PARSER LIMITATIONS
The parser is conservative and requires explicit player names for reliable
attribution. It supports common action verbs and flop/turn/river card strings,
but it is not a full betting-state solver. It does not yet infer 3-bets from a
plain 'raised' statement or infer all missing positions from a single LJ anchor
without an explicit dealer button. Check the preview before saving.

RUN TESTS
    python -m unittest test_handlogger.py
