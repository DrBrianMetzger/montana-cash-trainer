# Helena Cash Lab v1.1 — Real Player Pool

## Step 1 — Create the cloud tables (once)
1. Open Supabase → your MCT project → SQL Editor → New query.
2. Open `HELENA_PLAYER_POOL_SETUP.sql` from this ZIP, copy all text, paste it into SQL Editor, and click **Run**.
3. The script creates two private tables and seeds the 13 player aliases. It preserves existing aliases if rerun.

## Step 2 — Update GitHub
1. Open the root of your Montana Cash Game Trainer GitHub repository.
2. Upload `helena_player_pool.py` (new file).
3. Replace `helena_cash_lab.py` with the version in this ZIP.
4. If you have not installed Helena Cash Lab v1.0 yet, also upload `app.py` from this ZIP. If you already installed v1.0, **do not replace your current app.py**; it is unchanged in this patch.
5. Commit changes. Streamlit Community Cloud normally redeploys after the commit.

## Step 3 — Test
1. Open Helena Cash Lab → **Real Helena Player Pool**.
2. Select Adam; confirm his initial qualitative TAG notes.
3. Open **Add player** and create Tina.
4. Open **Log hand / observation**, choose Tina, HJ, Limp, 98o, and enter your observation.
5. Refresh the browser. Confirm Tina and the observation remain. They are stored in Supabase.

## Privacy and evidence
- Player aliases and poker observations are stored in Supabase, **not** committed to GitHub.
- The server-side SUPABASE_KEY must remain in Streamlit Secrets. Do not put it in code or screenshots.
- The Supabase SQL intentionally does not create public/browser-access policies. Use the server-side service-role key already configured for MCT.
- Do not include identifying personal information about players. Avoid treating qualitative reads as measured frequencies.
- This patch does not yet make real player profiles control the synthetic hand generator. That is the next development stage.
