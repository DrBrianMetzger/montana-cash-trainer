# Architecture

## Verified implementation

`app.py` creates `TrainingDB`, hydrates Streamlit session state, and routes the sidebar to feature renderers. `demo_streamlit.py` is a standalone Helena bot demo. Feature modules and tests live mostly at the root. `data/` holds the Pluribus index and historical pool inputs. `high_stakes/` holds the seed, trainer and dataset tools. `.github/workflows/` contains GitHub workflows.

| Area | Entry and internals |
|---|---|
| HandLogger | `handlogger.py` renders, parses, stores and exports. `handlogger_engine.py` provides betting status and action order. |
| Practice and simulation | `table_experience.py`, `table_ui.py`, `table_engine.py`, `simulation_lab.py`, and `simulation_3a_*`. `game_engine.py` backs the legacy developer option. |
| Helena and curriculum | `helena_cash_lab.py`, `helena_course.py`, `helena_player_pool.py`, `adaptive_drills.py`, and companion rules and bot modules. |
| Pluribus and solver | `pluribus_trainer.py`, `pluribus_library.py`, table, scoring and coaching modules, `gto_library.py`, and `solver_*`. |
| High Stakes | `high_stakes_visual.py` calls `high_stakes/trainer.py`; `high_stakes_log.py` manages observations and promotions with parser and pot helpers. `high_stakes/workflow.py` is a dataset CLI. |
| Persistence | `training_db.py`, `supabase_store.py`, and `helena_player_pool.PoolStore` handle different stores. See [data persistence](DATA_PERSISTENCE.md). |

## Development constraints

Prefer pure domain helpers for calculations. Keep Streamlit widgets and reruns in view modules. Introduce persistence changes through explicit, testable boundaries with backward compatibility and a recovery path. Scope state keys by room and rely on stable identifiers for saved records. Use the existing feature APIs unless a reviewed change requires a new contract.
