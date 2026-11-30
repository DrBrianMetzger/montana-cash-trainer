# MCT HandLogger Rev 4.0 — Action-First Capture

## Install (GitHub web interface)

1. Extract this ZIP.
2. In your existing MCT GitHub repository, replace the root-level `handlogger.py` with the file from `montana-cash-trainer-main/handlogger.py`.
3. Add `handlogger_engine.py` from the same folder to the repository root.
4. Commit both files to the branch deployed by Streamlit Community Cloud.
5. Refresh your Streamlit app. The HandLogger header should read **Rev 4.0**.
6. **Keep your existing `app.py`, secrets, and database tables.** No new SQL is required for this patch.

## Features

- One-tap A/R/C per actor; no wager amount required while capturing actions.
- Skipped players inferred folded; later raises reopen the action for remaining players.
- Betting order inferred from dealer button and occupied seats; heads-up handled separately.
- Deferred optional whole-dollar raise-to amount fields (one per bet/raise/all-in).
- Montana room shortcut **ME** points to the canonical **Brian Metzger** player record.
- High Stakes Live shortcut **Garrett** points to Garrett Adelstein.
- High Stakes Online shortcuts **Linus** and **PrOdigy** point to existing player identities.
- **Empty** shortcut clears a seat. Lineups persist between hands.
- Board picker, hand preview, library, and existing SQLite storage remain.

## Important limitations

This patch is based on the latest source ZIP available in this workspace, **Rev 3.7**. If your deployed Rev 3.9 contains newer Supabase persistence, replacing `handlogger.py` with this file would replace that newer integration with Rev 3.7's local SQLite implementation. **Do not deploy over Rev 3.9 without merging its cloud-storage changes first.**

This version provides the action-first engine and UI but is not a complete no-scroll, client-side mobile interface. Streamlit buttons still cause reruns. The player selection UI remains server-rendered.

Automatic fold inference requires correct dealer button and seating order; do not treat inferred folds as observed HUD opportunities. Wager amounts may remain unknown. Call amounts are not fabricated when raise sizes are unknown.

## Validation

Run `python test_rev40.py` from the extracted package root. The test covers 3-bet reaction, 4-bet reaction, skipped folds, and action order.
