# MCT v2.7.1 — Adaptive hand navigation fix

## Install
Upload **pluribus_trainer.py** to your GitHub repository root, replacing the existing file. Commit to main and wait for Streamlit to redeploy. Keep your existing **pluribus_adaptive.py** from v2.7 unchanged.

## Fixed
The `Choose historical hand` selectbox had its own persistent Streamlit widget state. Clicking `Deal random matching spot` changed `pb_index`, but the old selectbox selection overrode it on the rerun, sending the app back to Bundled example 1. The fix synchronizes both states before rerun. The same correction is applied to GitHub fetch, uploaded hands, and Next hand.

## Verification
Python syntax compilation and six adaptive unit tests passed. Live Streamlit redeployment and end-to-end clicking have not been tested here.

## Test
1. Select Adaptive, filters Any.
2. Tap Deal random matching spot.
3. Confirm `Choose historical hand` now displays a Pluribus library hand, not Bundled example 1.
4. Finish it, then tap Deal random matching spot again.
5. Confirm the hand changes and its decision starts correctly.
