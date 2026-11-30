# MCT HandLogger Rev 4.1 — compact mobile layout

This is an update to the supplied **Rev 4.0 Merged Rev 3.9** package. It preserves the supplied SQLite/Supabase synchronization module and the action-sequence engine.

## GitHub installation
1. Open your MCT GitHub repository.
2. Upload/replace `handlogger.py`, `handlogger_engine.py`, and `mct_handlogger_supabase.py` from this ZIP at the same paths as the existing files.
3. Commit the changes. Streamlit Cloud should redeploy automatically if connected to that branch.
4. Keep your existing Streamlit secrets and Supabase table. No schema change is required by this UI revision.
5. On mobile, open the HandLogger, confirm your room and lineup, then tap **Start Logging**. The table editor is hidden during logging.

## Changes
- Compact CSS for mobile buttons, spacing, and input heights.
- Seat diagram shown during table setup only; seats remain editable using **✎ Seats**.
- Betting is above the board; one horizontal row per pending player with A/R/C.
- Dealer selector abbreviated to `D S#`.
- Board card picker opens only when a board slot is tapped, then closes on card selection.
- Reduced instructions and notes height.
- Preserved existing automatic skipped-fold inference, reaction cycles, amount entry, saving, and room/player data.
- StanleyTang is already present in the supplied default roster. If missing from your deployed list, check that the relevant roster initialization/synchronization has run.

## Known limitations
- The existing action engine and UI use Streamlit reruns; the design is more compact but not a custom real-time JavaScript component.
- Selecting the dealer remains a compact dropdown, not an interactive dealer marker on the felt.
- Inferred folds are only as reliable as the action order; set the dealer button when known.
- The existing betting engine does not fully distinguish all-in players from players who can act again; treat complex side-pot sequences cautiously.
- Native Streamlit responsive layout may vary with phone/browser versions. Validate on your phone.
