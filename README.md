# MCT Pluribus v2.3 — End-of-hand scoring

Replace ONLY `pluribus_trainer.py` in your GitHub repository. Commit and let Streamlit redeploy.

## New flow
- Choose a prediction and confidence.
- Press **Lock prediction & continue** to go immediately to the next Pluribus decision.
- No correct/incorrect feedback or recorded action is revealed mid-hand.
- On the last decision press **Finish hand & show score**.
- See the complete hand score, each prediction vs actual action, confidence, and error pattern.
- Replay the hand or select the next hand.

## Preserved
- Existing black-background green table, position circles, player cards and chips.
- Existing database prediction saves and dashboard.
- Existing hand selection, import, replay details, and JSON export.

## Notes
- Prediction agreement is not a GTO/EV score.
- Replaying a hand retains the first submitted prediction for each decision; to retake with fresh scoring, a future attempt-history feature is needed.
- The full app has not been deployment-tested.
