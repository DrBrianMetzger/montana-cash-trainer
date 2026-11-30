MCT HANDLOGGER REV 3.1 — INSTALLATION
====================================
1. Download and extract MCT_HandLogger_Rev_3_1.zip.
2. In the existing Montana Cash Game Trainer GitHub repository, replace handlogger.py with the supplied handlogger.py.
3. Do not replace app.py if it already imports and calls render_handlogger().
4. Commit the change and wait for Streamlit Community Cloud to redeploy.
5. Open HandLogger and verify the title reads "Rev 3.1".
6. Choose a room. Select a player from the compact picker and tap the intended seat.
7. Set dealer button if desired; press Start Logging.
8. The table remains above hand notes. Tap a Montana seat to update its estimated stack or mark a bust.
9. For player replacement, choose Edit lineup, select replacement player, then tap the seat.
10. Export a JSON backup regularly from the Hand Library / backups expander.

NOTES
- All 33 Cat's Paw players and the Zebra, Helena, LiveHighStakes, and OnlineHighStakes rosters are preserved.
- High Stakes stack estimates are not required. NPCs can fill unknown opponents.
- Stack history is stored in the new seat_changes SQLite table; previous data is not deleted.
- Seat numbers stay fixed. Dealer button can be moved from the logging view.
- The new compact layout uses CSS to prevent Streamlit columns from stacking on mobile. Actual mobile-browser rendering has not been tested in this environment; please verify on your phone.
- Local SQLite on Streamlit Community Cloud is not durable; export backups. Supabase and automatic CASH LABS/LeakExploitFinder synchronization remain future work.

TESTS
python -m unittest discover -p 'test*.py' -v

FILES
handlogger.py — drop-in Streamlit module
README_INSTALL.txt — these instructions
test_handlogger_rev2.py, test_rev3.py, test_rev31.py — automated tests
