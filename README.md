# Montana Cash Game Trainer — Pluribus v2.2

## GitHub installation (no terminal)

1. Back up your existing GitHub versions of the four files below.
2. Replace **pluribus_trainer.py**, **pluribus_table.py**, **pluribus_metrics.py**, and **pluribus_dashboard.py** using the files in this ZIP.
3. Commit changes and let Streamlit Community Cloud redeploy.
4. Open **Pluribus Decision Lab** and **Pluribus Dashboard** from the existing sidebar. No `app.py` changes are required if v1.9 navigation is already installed.

This patch is based on the v2.1 files provided earlier, not on a live GitHub checkout. It preserves the black page background, green oval, cards, chip markers, seat circles, and compact decision controls.

## Improvements
- Immediate correct/mismatch feedback with your prediction, recorded action, and confidence.
- 10 agreement points for a match; 0 for a mismatch. **Not poker EV or GTO scoring.**
- Confidence-dependent coaching text without claiming knowledge of Pluribus's reasoning.
- Dashboard: recent-30 accuracy, confusion matrix, recurring prediction-error description, street breakdown, confidence calibration, JSON export.
- Compact five-option confidence control; move on-table action history toward the middle of the felt to avoid hero-seat overlap.
- Session statistics collapsed by default to keep the interface compact.
- Save-to-database fallback for environments where the Pluribus session was not initialized.

## Limits
- The historical decision's recorded action is a single sample, not a mixed strategy, solver EV, or proof of optimality.
- Seat badges remain 1–6 until button and blind metadata are verified; no fabricated BTN/CO/UTG labels.
- Confidence 1–5 is not a calibrated probability.
- Persistent prediction records depend on the existing MCT TrainingDB and hosting storage. Export backups regularly.
- The included unit tests validate the scoring helpers, not the live Streamlit deployment.

## Tests
`python -m unittest test_pluribus_v22 -v`
