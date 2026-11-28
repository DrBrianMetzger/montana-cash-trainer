# MCT Population Comparison Dashboard — install in GitHub browser

1. Open `DrBrianMetzger/montana-cash-trainer` on GitHub, branch `main`.
2. Upload **population_dashboard.py** to the repository root (alongside `app.py`).
3. Upload the three included files to the repository's **data/** folder: `historical_pool_stats.csv`, `validation_report.json`, and `pluribus_hud_reference.csv`. Do not upload the ZIP itself into the repository.
4. Open the current **app.py** on GitHub and click the pencil (Edit).
5. Add this import near the other imports:

```python
from population_dashboard import render_population_dashboard
```

6. Locate the `sections=[...]` navigation list. Add `'Population Comparison Dashboard'` as an item in that list (e.g., immediately after `'Pluribus Dashboard'`).
7. Locate the navigation chain with `elif page=='Pluribus Dashboard':`. Add this branch before the `High Stakes Decision Lab` branch:

```python
elif page=='Population Comparison Dashboard':
    render_population_dashboard()
```

8. Click **Commit changes**. Streamlit Community Cloud will redeploy automatically from GitHub.
9. Open the app, select **Population Comparison Dashboard**, and confirm 8-handed VPIP = 19.9%, PFR = 9.0%, and 139,728 player-hand observations.

**No new pip packages, Supabase tables, secrets, or GitHub Actions are needed.** Existing app modules remain unchanged except for the two small navigation additions. Uploaded Helena/modern CSV files are per-session inputs; they are not yet persisted to Supabase. The included Pluribus reference numbers are community-reported and should not be represented as raw-hand calculations.
