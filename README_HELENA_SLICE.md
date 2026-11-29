# Helena Exploit Testing — first bounded slice

## Install in GitHub browser
Upload the six Python files (`app.py`, `helena_bot.py`, `helena_isolation.py`, `helena_experiment_ui.py`, `test_helena_slice.py`, and `simulation_lab.py`) to the repository root. The included `app.py` and `simulation_lab.py` are based on the locally available **MCT-Simulation-Lab-Milestone-1.zip**, not verified against live GitHub. Review/merge newer changes before replacing them. `simulation_lab.py` is unchanged and only included for convenience. No Supabase migration is required.

## Features
- `HelenaLimpCaller.decide(game_state)` is an original, Fullhouse-style interface. No external bot code was copied.
- Practice Table: legacy heads-up developer engine has optional bot response. Its existing game engine remains authoritative for legal actions, bet accounting, and the $800 cap. Bot cannot play complete hands or reliably identify top pair because the legacy engine does not deal cards/boards.
- Simulation Lab: new expandable experiment for three profile variants, seeded paired $10/$14/$18 raises, 95% paired normal-approximation uncertainty ranges.
- All outputs are **showdown-only preflop model proxies**, not credible full-hand isolation EV. Opponent hole cards are random conditional on call; no calibrated range, no postflop decision policy, no real cap settlement, no 100-dealt-hands metric. HU means one caller in a fixed single-limper spot. `n` is qualifying isolation opportunities per variant.
- Rake: assumed flat $2 per hand, even when preflop folds; verify local no-flop-no-drop and cap accounting. The gross pot for a call is $2*raise_size+$3 dead blinds. Gross pot stays below $800 for these experiments. No rake is included in the $800 cap for this low-pot example beyond being deducted from gross winnings.
- No quantitative calibration was done from Helena logs: records were not queried and no qualifying denominator is known. Qualitative tendencies are based on prior observations; all frequencies are marked assumptions.

## Verification
`python -m unittest -q test_helena_slice.py` (5 tests passing); deterministic 300-opportunity seed 42 comparison executed. Streamlit GUI and live GitHub deployment not exercised in this environment. Run both UI smoke tests after upload.

## External references
Fullhouse Engine MIT license: https://github.com/mbatv/fullhouse-engine . Interface pattern reviewed; no copied source, so no external license notices required for the original code. Yosief and QuantPlay used only as conceptual references; no source copied.
