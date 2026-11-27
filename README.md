# MCT v1.8 — Evidence-aware Mastery and Hand History

This is an incremental upgrade based on the previously delivered **v1.7 app.py**, not a full application replacement. It preserves the existing sidebar modules and adds **Mastery & Hand Histories**.

## Upload to GitHub repository root

**New:** `mastery_engine.py`, `hand_history.py`, `mastery_dashboard.py`, `pokerbench_adapter.py`.

**Updated:** `adaptive_drills.py`, `app.py`.

**Tests:** `test_v18.py` (optional in deployment). Python 3.10+ and existing `streamlit` dependency are sufficient; no additional pip dependencies.

If you have edited `app.py` since v1.7, do not blindly replace it. Instead:
1. Add `from mastery_dashboard import render_mastery_dashboard`.
2. Add `'Mastery & Hand Histories'` to the `sections` list.
3. Add the `if page=='Mastery & Hand Histories': render_mastery_dashboard()` branch before the existing Practice Table branch, changing that branch's `if` to `elif`.
4. In your existing `adaptive_drills.py`, add the imports and `HandHistory().add(...)` call from the bundled updated version.

## PokerBench sample

Download a small **CSV/JSON/JSONL** sample of the `RZ412/PokerBench` dataset separately and upload it using the new dashboard. The adapter expects `instruction` and `output` fields. The 8 MB / 10,000 row upload limits are intentional for Community Cloud. **No dataset is bundled or downloaded automatically.** Dataset action labels are benchmark references, **not** full GTO strategies, action frequencies, or EVs. Natural-language instructions are displayed as text; we do not invent cards, stacks, or betting history to force them into the visual table.

## Scoring

The six attributes are Value Betting, Bluffing, Hand Reading, Range Tracking, Bet Sizing, Bluffcatching. Scores are separated into Coaching alignment, Benchmark agreement, Verified GTO, and Modeled exploit. The latter two remain blank unless validated EV regret is supplied. These are descriptive metrics, not a calibrated psychometric model. A category may contribute to multiple skills; skill weights are explicit in `mastery_engine.py`. Fewer than 20 observations are flagged as limited evidence.

## Hand history scope

Each **new Adaptive Drill decision** records the visible hand, board, position, pot, question, action, coaching baseline, and feedback into a separate SQLite ledger. PokerBench decisions also enter that ledger. **Existing full-play Montana table actions, Pluribus decisions, and earlier training records are not automatically backfilled**; they remain in the existing `training_db.py` store until adapters are built. This is a decision-evidence history, not yet a complete multi-street hand replayer.

## Backups

The new ledger uses `mct_evidence.sqlite3`, separate from existing `trainer.sqlite3`. Use **Download evidence backup** in Mastery & Hand Histories AND the existing **Download complete backup** in the sidebar. Both local SQLite databases may be reset by Streamlit Community Cloud.

## Test

`python -m pytest test_v18.py` (with pytest installed locally). The ZIP includes all required new/updated source modules but relies on the existing v1.7 installation and its other modules (`helena_course`, `training_db`, `solver_explorer`, etc.).
