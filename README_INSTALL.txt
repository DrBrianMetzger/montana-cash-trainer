MCT 3C.3 — Expanded Helena Player Pool

1. Extract this ZIP.
2. In GitHub open your montana-cash-trainer repository.
3. Upload helena_bots.py, simulation_3a_engine.py, and simulation_3a_ui.py to the ROOT of the repository. Choose to replace the existing versions.
4. Commit changes; wait for Streamlit deployment.
5. In MCT Simulation Lab click End session / change lineup, choose seven distinct opponents, adjust their starting stacks, then start the session.

New profiles: David Dobbins, Sara Dobbins, Diana McDonald, Russell, Noa, Thomas, Kurt, Shawn. Existing profiles retained.

No Supabase changes; no changes to app.py or green-table renderer.

IMPORTANT: opponent frequency weights are assumptions, NOT measured frequencies. Noa is a heuristic GTO-aware approximation, NOT a solver. Scenario frequency control and full engine regression testing remain future work. Trevor session tracking currently requires Trevor in seat 2; leave Trevor in seat 2 if you want the session summary/rebuy feature.
