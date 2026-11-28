# High Stakes Decision Lab — visual room patch (review build)

## Scope and source status

This is a review patch prepared from the **uploaded app.py** and the **411-hand CoinPoker JSONL** available in the conversation. The actual current GitHub checkout and `high_stakes/trainer.py` were **not accessible** in the execution environment. This package is **not** a verified modification of the live GitHub repository. The updated `app.py` is based on the uploaded file and must be diffed against current main before replacing it.

## Changes

- `high_stakes_visual.py` — new Streamlit room, with the same green felt, cards, seat badges, action recap, decision form, reveal card, and isolated `hs_v_*` keys. Reuses `card_html` and `POSITION_COLORS` from `pluribus_table.py`.
- `app.py` — replaces only the previous inline High Stakes renderer with a wrapper calling the new module. Existing Pluribus sidebar and prediction synchronization code is otherwise unchanged **relative to the uploaded app.py**.
- `test_high_stakes_visual.py` — unit tests for 411 seed count, board visibility, anonymous folds, sizing and 2–10 seat coordinates.

## Installation into current repo

1. Add `high_stakes_visual.py` at repository root.
2. In **current** `app.py`, preserve the existing `load_high_stakes_seed` and sidebar navigation. Replace the **body** of `render_high_stakes_room()` with:

```python
def render_high_stakes_room():
    from high_stakes_visual import render_high_stakes_room as render_visual_room
    render_visual_room(load_high_stakes_seed)
```

3. Keep existing `high_stakes/trainer.py`, `high_stakes/seed/hands.jsonl`, `pluribus_table.py`, and all Pluribus files unchanged. Do **not** overwrite current `app.py` with the bundled copy without comparing first.
4. Optional: add `test_high_stakes_visual.py` at repo root and run `python -m unittest test_high_stakes_visual.py`.

## Important caveats

- The UI calls the existing `high_stakes.trainer.decisions()` and `reveal()` API exactly as the uploaded `app.py` did. The `reveal()` function is called **only after** a guess is locked.
- The UI assumes `spot['history']` is already truncated **before** the decision by the existing trainer. This cannot be verified without its source. Check this before deployment to avoid exposing the answer in history.
- `spot['board']` is limited to 0/3/4/5 cards according to the decision street. Unknown opponent hole cards remain face-down. No opponent hole cards are displayed, even when the source hand has showdown cards.
- Starting stacks and street-start pot are labeled as such, not estimated current stacks or pot.
- Anonymous folds are not assigned to any named player.
- The 411-hand JSONL was locally inspected and a copy used for testing. The user-specified **28 decision spots** for PR0DIGY/River/150+/known cards could not be verified without the actual `high_stakes/trainer.py` implementation.
- No browser-based Streamlit, narrow-viewport, next/guess/reveal, alternate-player, or Pluribus regression check was possible in this environment. Run those on the current app after integrating.
