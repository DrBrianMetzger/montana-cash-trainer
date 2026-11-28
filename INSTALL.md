# MCT Supabase persistence patch

This is a patch assembled from the uploaded files, **not** a live GitHub checkout.

## Files to upload to repository root
- `training_db.py` (replace existing)
- `supabase_store.py` (new)
- `pluribus_trainer.py` (replace only if your repository has the uploaded v2.9 version; otherwise apply the single `RuntimeError` exception-handler addition)

## `app.py` integration
The included `app.py` is based on the older High Stakes Visual Room review patch. **Do not overwrite a newer `app.py` blindly.** Instead, in your existing app's sidebar replace the old caption about temporary SQLite storage with the Supabase status/sync block from this patch. The `TrainingDB` adapter already automatically reads/writes Supabase without modifying `app.py`.

## Setup
Your Streamlit Community Cloud app secrets must contain `SUPABASE_URL` and `SUPABASE_KEY`. The key must be a **server-side secret** (`sb_secret_...`), never a publishable/anon key, and must not be committed to GitHub. Keep RLS enabled; no public policies are required when the backend uses a secret key with appropriate privileges.

The existing `public.mct_predictions` columns are used. `decision_id` holds the original unique Pluribus hand/decision key; `metadata.hand_key` also preserves it. For stronger duplicate protection, after confirming no duplicates exist, run in Supabase SQL Editor:

```sql
create unique index if not exists mct_predictions_trainer_decision_unique
on public.mct_predictions (trainer, decision_id);
```

## Test
1. Deploy patch and refresh Streamlit. Sidebar should say Supabase configured.
2. Play one *new* Pluribus decision, then refresh the Supabase Table Editor. A row with `trainer=pluribus` should appear.
3. Restart the Streamlit app and confirm the dashboard still shows the prediction.
4. Check a missed decision and verify its coaching context remains available.
5. If you still have previous predictions in local SQLite on the running instance, click `Sync local Pluribus history to Supabase` **before rebooting**. Local SQLite may already have been erased on prior restarts.

High Stakes prediction persistence is **not** included, because the uploaded High Stakes patch does not include its actual `high_stakes/trainer.py` implementation or a verified save hook. Other MCT SQLite tables remain ephemeral.

## Security
An earlier screenshot exposed part of a Supabase secret key. Rotate that key if it was ever shown in full to others; replace it in Streamlit Secrets. Never share secret values in screenshots.
