# MCT Pluribus v2.7 — Adaptive training upgrade

## Install (no command line)
In your GitHub repository `montana-cash-trainer`, upload/replace **only**:
1. `pluribus_trainer.py` (replace existing)
2. `pluribus_adaptive.py` (new)

Commit changes to `main`, wait for Streamlit redeploy, and refresh the Pluribus Decision Lab. **Do not replace `app.py`, `pluribus_table.py`, `pluribus_library.py`, the GitHub workflow, or the indexed PHH library.** The existing 7,134-hand library remains intact.

## Improvements
- Adaptive chooses from the matching library with weights based on prediction agreement by **position, street, spot and last aggressor position**, not only street.
- At least **25% random exploration** so you still encounter new situations.
- Sample-size shrinkage prevents one incorrect decision from dominating practice. Confidence 4–5 mistakes receive a small additional priority weight.
- Review priorities require >=3 observations.
- Captures index-derived position/spot/opponent metadata with new decisions.
- Adds optional **Download my adaptive history** and **Import history** JSON controls. This is a portable backup, **not automatic durable cloud persistence**.
- Old v2.6 records without position/spot still count toward street-level adaptive weighting.
- Preserves green table, chips, position circles, action prediction, end-of-hand scorecard, Random and Targeted modes.

## Limitations
- Pluribus prediction agreement is **not** GTO accuracy, exploit EV, or a verified solver score.
- The app still saves predictions through its existing `TrainingDB` interface when passed in; cloud-hosted local SQLite may be ephemeral. Export JSON to retain adaptive evidence reliably.
- Adaptive weighting is an interpretable heuristic, not a calibrated mastery model.
- For loaded library hands, metadata is matched by `path` and `action_index`. For bundled/manual hands without index metadata, street remains available but other categories may be blank.
- The six-attribute mastery dashboard is not changed in this patch.
- Local Python syntax and adaptive tests passed; no deployed Streamlit end-to-end test has been run.

## Recommended first test
In Adaptive mode choose Any filters, play 3–5 hands and finish them. The caption should show review priorities once 3+ scored decisions exist in a category. Export history, refresh, and optionally import the backup. Then try Targeted BB/Turn and verify position and situation captions on selected decisions.
