# MCT 3C.1 — Helena Behavioral Bot Policy

## Included
- `helena_bots.py`: standard-library-only bot profiles, five/seven-card hand evaluation, basic preflop and postflop decision policy, legal-action fallback and explainable rules.
- `demo_streamlit.py`: isolated Streamlit demo (not a replacement for the green table).
- `tests/test_bots.py`: smoke tests.

## GitHub installation (browser)
1. Open your MCT GitHub repository.
2. Choose **Add file → Upload files** and upload `helena_bots.py` into the repository root. Commit changes.
3. Optionally upload `demo_streamlit.py` and the test file, preserving the `tests` folder.
4. Do **not** replace `app.py`. The bot engine is intentionally not auto-wired into your existing simulator because the current engine API has not been inspected.
5. After checking the actual full-hand engine, call `decide(PROFILES['trevor'], context, rng)` from its bot-turn handler and execute the returned action through the existing engine's validated action dispatcher.

## Example integration (adapt to actual engine)
```python
from helena_bots import PROFILES, DecisionContext, decide

context = DecisionContext(
    hole=('Ah', 'Kd'), board=(), position='BTN', pot=13,
    to_call=0, stack=300, effective_stack=250,
    legal_actions=('check', 'raise'), min_raise_to=4,
)
decision = decide(PROFILES['jen17'], context)
# Pass decision.action and decision.amount to YOUR engine's legal action executor.
# Record decision.rule and decision.reason in YOUR hand-history system.
```

## Integration requirements
- Engine must supply exact `legal_actions`, `min_raise_to`, `current_street_bet`, `to_call`, `stack`, `effective_stack`, `pot`, and cards for each decision.
- `amount` for a raise means **total contribution on the current street**, not increment over call.
- Bet/raise legality, pot-cap enforcement, all-in, side pots, rake, dealing, payouts, and state persistence remain the responsibility of the existing full-hand engine. This module does **not** implement them.
- Policy is a **prototype**, not a validated poker strategy or EV solver. Profiles' numerical frequencies are provisional assumptions; observed anecdotes are recorded separately.
- Do not use `demo_streamlit.py` as the deployed `app.py`.

## Test locally or in a GitHub Actions job
`python -m unittest discover -s tests -v`

## Next integration step
Provide the current `app.py` and full-hand engine module(s), or a ZIP of the current repository, to produce a drop-in patch without breaking Pluribus, the green table, or other modules.
