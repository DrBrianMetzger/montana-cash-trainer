# MCT historical player-pool statistics — Step 2

## Upload these two files to GitHub

1. Upload `calculate_pool_stats.py` to the **repository root**.
2. Upload `calculate-helena-pool-stats.yml` to **`.github/workflows/`**.
3. Commit both to the `main` branch.

## Run

1. Open **Actions** → **Calculate 2009 Historical Pool Stats** → **Run workflow**.
2. Enter the **run ID of your SUCCESSFUL** `Build Helena 2009 Hand Sample #2` run. Find it in that run's URL: `.../actions/runs/NUMBER`.
3. Click **Run workflow**. Wait for the green check.
4. Under the successful run's **Artifacts**, download `helena-2009-pool-stats`.
5. Upload that ZIP here so we can review the actual numbers and advance to full opportunity-based replay.

## Outputs

- `historical_pool_stats.csv`: VPIP, PFR, preliminary aggression factor, by table size, venue, and inferred blind level.
- `validation_report.json`: record counts and limitations.

**Accuracy limits:** This first calculation is a conservative descriptive baseline, not yet a validated poker HUD. Three-bet, c-bet, and check-raise rates are explicitly marked pending until all-in, blind, and betting-state replay are validated. Do not use these blank fields as zero rates. The sample is 2009 online poker, not the Helena live population.

The hand database itself is downloaded from the successful GitHub Actions artifact. You do not need to upload 8 MB of hand histories into the GitHub repository.
