# MCT Pluribus Compact Decision Interface v2.1

## Install through GitHub
1. Download and extract the ZIP.
2. In your Montana Cash Game Trainer GitHub repository, replace `pluribus_trainer.py` and `pluribus_table.py` with the two included Python files.
3. Commit the changes and wait for Streamlit to redeploy. **Do not replace** `app.py`, `table_ui.py`, or the dashboard.

## Changes
- Compact table on mobile, action selection directly underneath.
- Latest two actions shown on the felt, without duplicative history above the controls.
- Two face-down cards for opponents still in the hand; folded seats marked FOLDED.
- Full action history, replay, and PHH technical explanation moved to collapsed expander below prediction/reveal controls.
- Preserves existing confidence scoring, prediction persistence, reveal and session feedback.

## Limitations
- Seat numbers remain PHH seat numbers, not inferred position labels.
- Face-down cards mean the player is still active at this decision; cards are not revealed.
- Replay slider remains in the expander and does not animate the felt.
- PHH `cc` can mean check or call; `cbr` can mean bet or raise. Prediction categories may not correspond to all legal choices.
- Historical action agreement is not solver EV or GTO mastery.

## Verification
Python compilation and four unit tests passed. Full Streamlit deployment / phone rendering has not been tested.
