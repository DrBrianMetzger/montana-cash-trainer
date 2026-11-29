MCT Helena Bot Rules H01/H02/H03 — Update

This ZIP contains replacement files for the existing MCT 3A simulation engine.

INSTALL (GitHub browser):
1. Extract this ZIP.
2. In the root of your Montana Cash Game Trainer repository, upload:
   - helena_rules.py (replace existing)
   - simulation_3a_engine.py (replace existing)
3. Commit. Streamlit will redeploy.
4. The tests are optional and can also be uploaded:
   - test_helena_rules.py
   - test_helena_h03.py
Do not upload README_INSTALL.txt unless desired.

ASSUMED BOT BEHAVIOR (NOT MEASURED HELENA POPULATION DATA):
H01: Call with top pair and 8-J kicker 75% of the time facing river bets <=75% pot.
H02: Call with a nut flush draw on flop/turn 75% of the time when facing a bet.
H03: If a nut flush draw held on the turn misses on the river AND the bot
     has only high card, check 90% when checked to, fold 90% when facing a bet.
     Remaining 10%: attempt a small bluff if checked to (when legally possible),
     or call when facing a bet. All H03 decisions are logged in bot_rule_events.

Important: The existing fallback bot strategy remains simplistic. These rules
currently apply to all nonhero bots, not just a specific Helena profile.
No Supabase persistence or empirical calibration is added by this update.

Tests: python -m pytest -q test_helena_rules.py test_helena_h03.py
