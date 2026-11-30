MONTANA CASH GAME TRAINER — HANDLOGGER REV 3.0

INSTALL
1. Download and unzip the Rev 3.0 archive.
2. Open your existing Montana Cash Game Trainer GitHub repository.
3. Upload/replace handlogger.py in the same folder as app.py.
4. Commit. Streamlit will redeploy from GitHub.
5. Open the HandLogger page and confirm 'Rev 3.0' appears.

No app.py changes required IF your existing app.py already imports and invokes handlogger.render_handlogger().
Do not upload the test files unless you want them in your repository.

WHAT CHANGED
- Room choices: Helena, Cat's Paw, Zebra, LiveHighStakes, OnlineHighStakes.
- 33 named Cat's Paw regulars, plus crossover Trevor (34 visible).
- Zebra Rio and TyRoderick, with room-specific roster filtering.
- Live and online high-stakes featured-player rosters, aliases consolidated.
- Select player first, then tap seat on interactive 9-seat table.
- Empty seats may be filled with NPC1–NPC9 in high-stakes rooms.
- NPC actions can be parsed but do not generate named-player study decision records.
- Removed video title, video URL and timestamp entry from the Rev 3 UI.
- Existing database records are preserved via additive schema changes.
- Poker shorthand preview, save, hand library, JSON export.

LIMITATIONS
- Streamlit Community Cloud SQLite is ephemeral; export JSON backups.
- No automatic integration with CASH LABS, LeakExploitFinder, or Supabase yet.
- NPCs are generic placeholders, not a modeled poker opponent AI.
- Parsing is conservative and beta; review every parsed hand.
- Previous High Stakes room sessions remain in the database but the new room picker separates future sessions.

TESTS
Run: python -m unittest -q test_handlogger_rev2 test_rev3
Eight tests passed in development.
