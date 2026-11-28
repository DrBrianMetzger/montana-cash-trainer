# MCT v2.6 — GitHub-backed Pluribus Library

This is an **installable integration package** for your existing MCT Streamlit app. The public 10,000-hand PHH dataset is **not bundled in this ZIP**: the GitHub Actions workflow downloads the authoritative source and commits a compressed, categorized decision index into your own repository. The app then retrieves each selected hand on demand.

## Installation without a terminal

1. Back up your existing `pluribus_trainer.py` and `pluribus_table.py`.
2. Upload/replace `pluribus_trainer.py` and `pluribus_table.py` in your MCT GitHub repository.
3. Add `pluribus_library.py` and `build_pluribus_index.py` to the repository root.
4. Add `.github/workflows/build-pluribus-library.yml` **at exactly that path**, creating folders through the GitHub browser.
5. Commit changes.
6. In GitHub select **Actions → Build Pluribus Hand Library → Run workflow**. Wait for success. It will download the public source, generate `data/pluribus_index.json.gz`, and commit it.
7. Allow Streamlit Community Cloud to redeploy; open Pluribus Decision Lab. You should see the **actual indexed hand and decision counts**.
8. You can keep the existing `app.py`, dashboard, metrics and database modules. No new pip dependencies.

## Modes
- Random: random decision from the full index or filtered subset.
- Targeted: BB/CO/BTN/etc, street, facing open or 3-bet, last aggressor position, heads-up/multiway.
- Adaptive: prioritizes the lowest observed prediction-agreement street (simple heuristic, not an ML mastery model).
- Avoid repeats within current browser session; reset available.
- The training flow begins at the selected decision and continues through the remainder of that hand. Scorecard shows only attempted decisions.
- The green table, chips, badges, confidence and end-of-hand feedback remain.

## Notes and limitations
- Source: https://github.com/uoftcprg/phh-dataset (Brown/Sandholm Pluribus supplementary dataset). Indexed counts depend on valid six-handed hands with reliable blinds and Pluribus hole cards.
- PHH uses `cc` for check/call; index does not infer the exact check/call from this token.
- The index is built in GitHub, not on Streamlit Cloud. The PHH files themselves remain at the public source and are fetched per training spot.
- If GitHub is unavailable, existing bundled examples and manual upload still work.
- An app redeploy may reset in-memory random-history tracking. Predictions are saved through the existing MCT database.
- The code was locally syntax/unit tested, but end-to-end deployment and full-source index generation have not been run in this environment.
