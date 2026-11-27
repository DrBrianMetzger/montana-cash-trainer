# MCT Pluribus v2.4.1 — Always-visible position labels

## Install
Replace only `pluribus_table.py` in your GitHub repository. Commit and wait for Streamlit redeployment.

## Fixes
- Detect SB/BB correctly when the small blind occurs later in the seat list than the big blind (blind wraparound).
- Show the actual position (SB, BB, UTG, HJ, CO, BTN) in the colored circle for each player.
- Add `YOU · CO` (or the actual verified position) directly inside Pluribus's seat, not only in a circle.
- Preserve the black background, green felt, chips, cards, scoring and dashboard.
- If blind/action data is insufficient or inconsistent, show seat numbers instead of guessing positions.

## Validation
Run `python -m unittest test_position_v241.py -v` in a Python environment with Streamlit installed (or test uses a Streamlit stub).
