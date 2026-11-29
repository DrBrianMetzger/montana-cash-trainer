MCT 3A.1 — Shared Green Table Integration

Upload BOTH Python files to the ROOT of your existing GitHub repository:
  pluribus_table.py
  simulation_3a_ui.py

GitHub web interface: Add file > Upload files > drag these two files > Commit changes.
Replace the existing files when prompted. Keep all other files unchanged.
Wait for Streamlit to redeploy, then open Poker Simulation Lab > Full-Hand Play · 3A.

The Full-Hand Play table now uses the same CSS, cards, felt, seats, chip icons, and action rail as Preflop Practice, extended to eight seats. Hero cards are shown; opponent cards stay hidden until showdown. Display uses current engine stacks, board, pot, and street contributions, rather than reconstructing them from PHH actions.

The existing Pluribus renderer is unchanged in behavior, apart from moving its existing CSS into a shared helper.

Limitations: The 3A game engine remains a research prototype. Pot-cap/side-pot rulings and rake still need validation; this update changes presentation, not betting logic. 3A session stats remain local to Streamlit.
