# MCT 3C.2 — Helena Stack and Trevor Session Patch

Upload the three Python files in this ZIP to the **root** of your existing MCT GitHub repository, replacing `simulation_3a_engine.py` and `simulation_3a_ui.py`. The test file is new. Do not replace `app.py`, `helena_bots.py`, or other training modules.

Changes:
- Starting-stack defaults (YOU, Trevor, Iggy, Steve, Jen17, Alex, Passive Helena Regular, Short-Stack Recreational): $200, $200, $80, $100, $120, $200, $150, $60. All but Trevor and short-stack range are provisional and editable at session setup.
- Trevor's peak session profit and drawdown appear after completed hands.
- A **manual, optional** $200 rebuy is offered when Trevor busts, at most once. The model does not pretend to know his actual rebuy probability.
- A notice appears after Trevor's peak-profit drawdown reaches $150 (illustrative trigger only). Automatic cash-out and seat replacement are deliberately not implemented; those require validation of seat/button handling.
- Existing bot policy, table, $800 gross cap and session-local statistics remain unchanged.

**Important:** Start a NEW Helena session (End session / change lineup) to apply the new buy-ins. Existing Streamlit sessions keep their prior stack values.

Local test: `python -m unittest test_trevor_session test_simulation_3a -q` (6 tests passed in the development environment). This does not establish correctness of all betting rules, rake, cap or bot behavior.
