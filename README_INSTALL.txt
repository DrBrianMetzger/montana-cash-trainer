MCT HANDLOGGER REV 2.0 — HIGH STAKES USABILITY PILOT
===================================================

CONTENTS
- handlogger.py       Replacement for the existing Rev 1.0 HandLogger module
- test_handlogger_rev2.py  Automated parser / seating / persistence tests
- README_INSTALL.txt  These instructions

WHAT'S NEW
1. High Stakes selected by default in the room selector (other rooms remain available).
2. Visual 9-seat felt table: select a player from the roster, then tap a seat.
3. Preloaded High Stakes roster includes Garrett Adelstein, Andrew Robl, Linus Loeliger,
   PrOdigy, Matt Berkey, DavyJones, NikAirBall, Bill Klein, AndyStacks,
   TaxHere, Biluzin, Mariano, Wesley, Vertucci, EWass, JRB,
   Patrick Antonius, Limitless, Berri Sweet, Daniel Cates, and Tom Dwan.
   Player aliases Robl, MattBerkey, LinusLlove, PatrickAntonius,
   and Prodigy resolve to their existing canonical player IDs.
   Cat's Paw includes all 26 regulars supplied by the user.
   High Stakes and Montana rosters are filtered separately.
4. Search player registry; add a new player without leaving the table.
5. Tap a seat with no player selected to empty it or toggle dealt-in status.
6. Save a video title, URL, and a timestamp for each logged hand.
7. Parser recognizes unique first names and surnames (e.g., Garrett, Robl),
   positions, streets and cards, and some inferred preflop raise classes.
8. A position anchor can infer the button from a populated lineup.
9. Every saved hand automatically appears in the Hand Library and its observed
   named actions are indexed in hand_decisions for future study integrations.
10. JSON backup includes the new study index and remains available in the UI.

SAFEST GITHUB UPDATE — DO NOT OVERWRITE app.py
1. Extract this ZIP on your computer.
2. Open your Montana Cash Game Trainer repository on GitHub.
3. Locate handlogger.py in the repository root.
4. Click handlogger.py, then the pencil (Edit this file).
5. Replace its entire contents with the new handlogger.py contents, OR use
   GitHub's Add file > Upload files to replace the existing file.
6. Commit directly to the branch that Streamlit deploys.
7. Wait for Streamlit to redeploy; open the existing HandLogger sidebar item.
8. Confirm the heading reads 'HandLogger · Rev 2.0 · Expanded Rosters'.

Your app.py already imports `render_handlogger` from `handlogger`, so no
app.py replacement or navigation change should be necessary.

FIRST GARRETT VIDEO TEST
1. Choose High Stakes.
2. Open Video / session details, enter the recording title and video URL,
   then save recording details.
3. Select Garrett from the roster and tap his physical seat. Repeat for the
   other visible players. Use Add a new player for missing names.
4. If known, choose the dealer-button seat; otherwise say a player's position
   in the hand shorthand and let the parser attempt to infer the button.
5. Enter a hand in shorthand. Example:
   Garrett BTN opened to 2500. Robl BB called. Flop Kh 8d 4c.
   Robl checked. Garrett bet 1800. Robl raised to 7500. Garrett called.
6. Click Preview parsed hand. Check actor, street, board, amount, and position.
7. Click Save hand. Confirm it appears under Hand Library.
8. Download complete HandLogger backup (JSON) after each viewing session.
9. Record friction points: number of taps, elapsed seconds, parser mistakes,
   and missing features. Send screenshots and a shorthand sample for feedback.

IMPORTANT LIMITATIONS
- Rev 2.0 still uses local SQLite at data/handlogger.sqlite3. On Streamlit
  Community Cloud, this is EPHEMERAL. It can disappear on restart or redeploy.
  Export a JSON backup immediately after every session. Do not use as sole
  permanent storage. There is no JSON restore feature in this release.
- This release DOES NOT yet synchronize with Supabase, LeakExploitFinder,
  existing CASH LABS, or Adaptive Drills. It creates the hand_decisions study
  index in its own SQLite database for future integration. Do not interpret
  'indexed' as 'already playable in the High Stakes Lab'.
- The parser is deterministic and conservative. It is NOT a full poker engine,
  solver, or AI speech transcription service. Use your device's native keyboard
  dictation if desired. Review the parsed preview for mistakes.
- Incomplete video hands are NOT suitable for population VPIP/PFR calculations.
  No omitted action is treated as a fold. Do not infer actual tendencies from
  a small set of selectively broadcast hands.
- Previously stored Rev 1.0 records are preserved by additive database
  migrations on the same local SQLite file, if that file still exists.
- Physical seat numbers and the dealt-in flag are separate. If the table
  changes during a video, update the lineup before logging the next hand.

TESTS
Run from the folder containing handlogger.py:
  python -m unittest -v test_handlogger_rev2.py
The tests can run without Streamlit installed, but running the app requires
Streamlit and the dependencies already used by your MCT deployment.

REV 2.0 ROSTER UPDATE NOTES
- Replaces only handlogger.py; does not overwrite app.py or existing CASH LABS.
- Roster seeds are added by additive migration on startup.
- A player can be added to a Montana room without becoming a High Stakes player.
- Existing local SQLite data may disappear after cloud redeployment; back up first.
- HandLogger's own library and study index work, but there is NO automatic
  integration yet with Supabase, LeakExploitFinder, or High Stakes Decision Lab.
- If a previously used nickname is a duplicate of a canonical player, review
  existing records before merging; this update does not delete records.
