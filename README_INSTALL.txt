MCT LeakExploitFinder 1.1 — POPULATION DASHBOARD MERGE

This release MERGES the original Population Comparison Dashboard into the first tab of the existing Leak Finder. It preserves the 2009 historical dataset (including table-size splits), reported Pluribus HUD references, Helena/modern optional CSV inputs, comparison charts, and data-quality notes. All existing 1.0 tabs remain.

GITHUB INSTALL (browser):
1. Open the ROOT of your MCT repository (where app.py is).
2. Upload/replace app.py, leak_exploit_finder.py and population_dashboard.py from this ZIP.
3. Open the data/ folder in GitHub; upload/replace the three included files: historical_pool_stats.csv, pluribus_hud_reference.csv, validation_report.json.
4. Commit changes. Wait for Streamlit to redeploy.
5. Select LeakExploitFinder 1.1 -> Population Benchmarks. Select 8-handed. Check VPIP 19.9%, PFR 9.0%, 139,728 player-hand observations.
6. Confirm the four other tabs continue working.

Do NOT upload the ZIP itself. Do NOT delete other app files. No dependency or Supabase schema changes.

DATA INTEGRITY: 2009 figures are calculated historical online population stats, NOT Helena live frequencies or optimal strategy. Pluribus HUD reference is community-reported, not recomputed from Pluribus hands. Missing three-bet and c-bet values remain blank. High-stakes player statistics are NOT silently invented or linked in this release. Manual CSV inputs are optional and session-scoped.

Existing repository may contain newer app.py changes: compare before replacing. This package uses the app.py from the installed LeakExploitFinder 1.0 package.
