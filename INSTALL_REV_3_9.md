# MCT HandLogger Rev 3.9 — Supabase persistence

**Do these steps in order.** This release replaces the HandLogger module and adds a persistence adapter; it does not overwrite your existing Pluribus database or `app.py`.

1. In your **existing MCT Supabase project**, open **SQL Editor** and run `SUPABASE_SETUP_REV_3_9.sql` **once**. This creates only `public.mct_handlogger_state` with RLS enabled. It does not touch `mct_predictions`.
2. In Streamlit Community Cloud → your app → **Settings → Secrets**, ensure `SUPABASE_URL` and `SUPABASE_KEY` already exist (as used by your MCT Pluribus module). `SUPABASE_KEY` must be a server-side key with permission to read/write this table. **Never paste keys into GitHub or share them in screenshots.**
3. Upload **both** files to your GitHub repository root: `handlogger.py` (replace existing) and `mct_handlogger_supabase.py` (new). **Do not replace `app.py`.**
4. Commit and wait for Streamlit to redeploy. Open HandLogger and confirm **Rev 3.9** and the cloud-persistence caption. Check LiveHighStakes for **StanleyTang**.
5. Create a test player and save a test hand. Restart Streamlit; confirm both are still present. Check `public.mct_handlogger_state` in Supabase Table Editor; there should be one row with `id=primary` and an increasing `version`.
6. Download a JSON backup from HandLogger as a second copy of your data.

## Important migration details

- **On the first successful connection**, if the Supabase HandLogger table is empty, Rev 3.9 uploads the current local HandLogger SQLite data, including hands and players, if that local file still exists. If Streamlit has already reset that local file, earlier records cannot be recovered by this patch. Save/export existing hands **before deploying** whenever possible.
- Once the cloud snapshot exists, **Supabase is authoritative**. A new app instance loads the cloud snapshot; it does not merge potentially stale local copies automatically.
- If the cloud connection is unavailable, HandLogger **stops instead of silently saving to temporary SQLite**.
- Concurrent editing from two browser sessions can produce a conflict warning. Refresh to load the latest cloud state; this protects against silently overwriting another session, but is not a multiuser collaborative editing system.
- The snapshot stores the existing relational tables as JSON in one row. It is appropriate for the current personal HandLogger workload, but a later release should migrate to normalized Supabase tables for scale and fine-grained analytics.
- Existing Pluribus predictions and other MCT data remain unchanged. Automatic CASH LABS and LeakExploitFinder ingestion is **not** added by this release.

## Files
- `montana-cash-trainer-main/handlogger.py` — replace repository root `handlogger.py`
- `mct_handlogger_supabase.py` — add to repository root
- `SUPABASE_SETUP_REV_3_9.sql` — execute in Supabase SQL Editor; do not upload as a Python module
- `test_rev39.py` — optional local regression test
