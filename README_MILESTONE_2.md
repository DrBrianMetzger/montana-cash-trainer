# MCT Poker Simulation Lab — Milestone 2

## Installation (GitHub website)

1. Download and unzip `MCT-Simulation-Lab-Milestone-2.zip`.
2. Open your Montana Cash Game Trainer GitHub repository.
3. Find `simulation_lab.py` in the repository root; open it, click the pencil/Edit icon.
4. Replace its entire contents with the new `simulation_lab.py` and commit the change to the main branch. Alternatively upload the replacement using GitHub's upload-files workflow, ensuring it replaces the existing root file.
5. Confirm `helena_bot.py` is already present in the repository root. If not, upload the included file.
6. If you want the Strategy Experiments tab to run the existing Monte Carlo preview, retain `helena_experiment_ui.py` and `helena_isolation.py` (these are NOT replaced by this package).
7. Restart or wait for Streamlit deployment, then open **MCT Poker Simulation Lab**. No change to `app.py`, Supabase, or requirements.txt is needed if your existing app already has the lab in its navigation.

## Scope

- Adds game selection (cash or tournament), stack depth, and Helena opponent profile.
- Models an HJ limp opportunity and size-dependent fold/call response to hero isolation raises using existing `HelenaLimpCaller`.
- Separates Play Poker, My HUD & Performance, and Strategy Experiments.
- Keeps a session-only decision history with JSON download.
- No full-hand game, flop/turn/river, verified opponent population frequencies, EV, win rate, or standard HUD metrics. Those require additional development.
- **Important**: This is a bounded upgrade to the existing preflop prototype, not the final full-hand Milestone 2 vision. Its 6-max presentation is a sampled hero decision, not a complete six-player betting engine. The bot's assumed dollar-based call formula uses $2 per BB as a normalization for both cash and tournament scenarios.

## Compatibility and limits

Inspected local source: `MCT-Simulation-Lab-Milestone-1.zip`, `mct_helena_slice/simulation_lab.py`, `mct_helena_slice/helena_bot.py`, and `montana-cash-trainer-main (1).zip`. The live GitHub branch was not fetched, so inspect any changes you made after those snapshots before overwriting `simulation_lab.py`. The separate legacy `game_engine.py` refuses unresolved $800 cap wager cases and does not deal cards/boards; therefore this upgrade deliberately does not claim to reuse it for full-hand simulation.
