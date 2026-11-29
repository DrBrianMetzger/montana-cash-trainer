# MCT 3C.1 — Full-Hand Helena Bot Integration

## Install through GitHub (no command line)

1. Download `MCT_3C1_Integration_Files.zip` and extract it.
2. Open your existing `montana-cash-trainer` GitHub repository.
3. Select **Add file → Upload files**.
4. Upload **only** `simulation_3a_engine.py` and `simulation_3a_ui.py` from the extracted package, replacing the files with the same names in the repository root. Keep `helena_bots.py` in the repository; it was already present in the uploaded snapshot.
5. Commit the two changes to the main branch.
6. Wait for Streamlit Community Cloud to redeploy; refresh your MCT app.
7. Open **MCT Poker Simulation Lab → Full-Hand Play · 3A**. End the existing session and start a fresh one to load named opponents.
8. Play a few hands and expand **Why the bots acted (provisional model)** to inspect the decision rules.

## Changes

- Named opponents: Trevor, Iggy, Steve, Jen17, Alex Cummings, Passive Helena Regular, Short-Stack Recreational, Aggressive Regular.
- The existing `helena_bots.py` now controls the full-hand engine's bot actions.
- Legal betting and stack accounting remain in `simulation_3a_engine.py`.
- Decisions include a rule ID and explanation, accessible in the simulator.
- No Supabase storage added. Session statistics remain temporary.

## Important limitations

- Bot frequencies and opening ranges are **assumptions**, not measured Helena statistics.
- The engine remains a research prototype; $800 gross pot cap and short all-in dealer rulings require validation.
- Rake remains $0; displayed profit is **unraked**.
- This update does not guarantee strategically sound opponent behavior or reliable EV estimates.
- Starting seats use existing stack presets; edit stacks in the UI.
- The old version may remain in Streamlit session state until you end the session and start another.

## Validation performed

- Existing `test_simulation_3a.py` and `test_bots.py`: 10 tests passed.
- 300 complete bot-driven hands executed, with finished hands and pot accounting checked.
