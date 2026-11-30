# MCT HandLogger Rev 4.1 — Corrected

## Install to GitHub
1. Open your existing Montana Cash Game Trainer GitHub repository.
2. Upload and replace `handlogger.py`, `handlogger_engine.py`, and `mct_handlogger_supabase.py` in the same locations as the existing files.
3. Commit the changes and allow Streamlit Cloud to redeploy.
4. Keep existing Streamlit secrets and Supabase table; do not delete any data.
5. Open **LiveHighStakes** and tap **Edit Seats**. The single searchable **Find / select player** dropdown includes **Stanley Tang** (type `Stanley` to find him). Select him and tap his seat.

## Corrections
- Fixes the new `KeyError` in seat rendering by treating missing stack estimates as optional.
- Removes duplicate Search roster / Select player controls. Native Streamlit selectbox is searchable.
- Canonicalizes StanleyTang / Stanley Tang to one identity, preserves existing matching player ID, and seeds the LiveHighStakes roster at app startup.
- Keeps seat picker hidden while logging; use Edit Seats to change the lineup.
- Preserves existing betting UI, action engine, board picker, hand saving, and other source files.

## Validation
- Python source compiled successfully.
- Full interactive Streamlit/Supabase deployment tests were not run in this environment; verify on mobile after deployment.

## Note
If your deployed `app.py` uses a custom connection wrapper or migration initialization, retain it. This ZIP only contains the files supplied in the Rev 4.1 upload.
