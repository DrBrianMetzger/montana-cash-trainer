MCT SIMULATION LAB — MILESTONE 3A (RESEARCH PROTOTYPE)

GitHub browser installation:
1. Open your montana-cash-trainer repository on GitHub.
2. At the repository root, choose Add file > Upload files.
3. From this ZIP, upload ONLY these four files:
   simulation_lab.py (replace existing)
   simulation_3a_engine.py (new)
   simulation_3a_ui.py (new)
   test_simulation_3a.py (new)
4. Commit changes to the main branch.
5. Wait for Streamlit Cloud to redeploy; refresh the application.
6. Open MCT Poker Simulation Lab > Full-Hand Play · 3A.
7. Edit the Helena starting stacks if desired; select Start Helena session.
8. Play Fold/Call/Check/Raise, then Deal next hand. The HUD updates after completed hands.

WHAT IT DOES:
- Eight-seat Helena mixed-stack preset, editable buy-ins
- $1/$2 cash, gross $800 cap, integer-dollar betting
- Continuous hands, button rotation, showdown, main and side pots
- Basic assumption-based bots; completed-hand VPIP/PFR and JSON export
- Retains previous preflop trainer and experiments in adjacent tabs

LIMITATIONS / SAFETY:
- Rake is ZERO pending actual house rules; displayed net profit is UNRAKED.
- Opponent policies are illustrative and not calibrated to actual Helena data.
- The existing Pluribus renderer supports 6 seats, so the 8-seat 3A view uses a simple seat grid rather than the original green oval. Visual integration remains for a later update.
- Cap allocation uses a conservative matching-room model; uneven prior contributions and multiway short all-ins must be checked against actual Helena dealer rulings. Do not use this release to infer real-world strategy EV.
- Session state is in memory; use Export hand histories (JSON) before closing. Supabase persistence is planned for 3B.
- No tournament mode in 3A. Previous preflop practice retains its tournament option.

TESTS:
Run python -m unittest test_simulation_3a -q if you have a local Python environment. Three tests include 200 randomized full hands, chip conservation, pot cap, and a short-stack side pot.
