# MCT HandLogger Rev 3.4 — mobile field-entry update

## Install
1. Extract this ZIP.
2. Upload `montana-cash-trainer-main/handlogger.py` to the ROOT of your existing GitHub repository, replacing the existing `handlogger.py`.
3. Commit. Do **not** replace `app.py` or other modules.
4. Wait for Streamlit deployment, then open HandLogger and verify the heading says `Rev 3.4`.

## During a session
- Assign the table once. Cat's Paw defaults to eight seats, with an optional ninth.
- Use the existing compact Pluribus-style table to orient seats; edit stacks anytime by tapping the seat pill below the table.
- NPC1–NPC9 are available in Montana and High Stakes room rosters. They are placeholders, not population-stat samples.
- **Board:** choose the slot (three flop, one turn, one river), choose rank, then tap the suit. The card is placed and the target advances. Duplicate cards are blocked. Use `Clear board` to start over.
- **Actions:** choose street, actor, action and amount (for bets/calls/raises), then `Record action`. `Undo last action` removes a mistaken entry. These structured actions are authoritative and do not depend on text parsing.
- **Notes:** optional context/showdowns. Android Streamlit text areas may need a tap outside to apply the latest edit. You can use structured actions without typing notes.
- **Save hand → Next hand** saves the structured record, clears the board/actions/notes on the next rerun, and retains the table and stack estimates. `Discard current hand / Start blank` also clears the current draft.
- If only free text is supplied, it is stored with the old parser's tentative interpretation, flagged unverified, and **not indexed into study decisions** to prevent misleading attribution.
- Optional per-hand button seat can provide positions; it is not advanced automatically.

## Notes / limitations
- Native Streamlit widgets still require several taps for structured actions; this release does not embed a custom Android keyboard.
- The historical parser remains available as an unverified fallback, not a trusted source of statistics. Structured action entry is the reliable workflow.
- The card picker uses Streamlit controls, not the PokerCruncher app itself.
- Mobile rendering and Android keyboard behavior have **not** been verified on your device. Python compilation and the included database tests passed.
- Existing SQLite data is preserved by additive migrations, but Streamlit Community Cloud's local SQLite is ephemeral. Download a JSON backup after your session.
- Automatic CASH LABS / LeakExploitFinder synchronization is not implemented.
