MCT LeakExploitFinder 1.0 — GitHub web installation

SOURCE: app.py is based on the available repository snapshot 'montana-cash-trainer-main (6).zip'. If you changed app.py after that snapshot, back it up and merge the small navigation change instead of overwriting newer work.

1. Download and extract this ZIP.
2. Open your Montana Cash Game Trainer repository on GitHub.
3. At the repository ROOT (same folder as app.py), upload:
   - leak_exploit_finder.py (new file)
   - app.py (replacement based on repository snapshot)
   - test_leak_exploit_finder.py (optional tests)
4. Commit changes. Streamlit Community Cloud will redeploy.
5. Open the sidebar and select 'LeakExploitFinder 1.0'.
6. Upload an MCT simulation hand-history JSON in My Leaks.
7. In Data & Methodology, download CSV templates, enter observed opportunity counts and properly sourced benchmark ranges, and upload both to see comparison flags.

If your app.py has been updated since the snapshot, edit only these three lines instead:
  a) Add import: from leak_exploit_finder import render_leak_exploit_finder
  b) Replace sidebar entry 'Leak Finder — coming next' with 'LeakExploitFinder 1.0'
  c) Replace old placeholder page block with:
     elif page=='LeakExploitFinder 1.0':
         render_leak_exploit_finder(db)

LIMITATIONS / SAFETY:
- No manufactured GTO, Pluribus, Garrett or pro statistics.
- Opportunity-based comparison only; uploaded highlights do not imply representative frequencies.
- Uploaded CSV files are analyzed in memory; not automatically persisted to Supabase.
- Cap model is a simplified heads-up fresh-bet model, not a complete multiway jam engine.
- No existing poker engine or Supabase schema is modified.
- The default benchmark template contains EXAMPLE values only. Replace them with documented targets.
- Simulator hero stats are simulation results, not live-play statistics.
- This release does not auto-ingest existing Helena observation tables or compute equity from hole cards.
