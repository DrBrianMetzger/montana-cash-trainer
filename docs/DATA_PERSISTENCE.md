# Data persistence

## Verified source behavior

| Store | Current behavior |
|---|---|
| `trainer.sqlite3` | `TrainingDB` manages local sessions, decisions, references, screenshots, progress and Pluribus records. Its backup exports those tables, using merged predictions where available. Restore validates structure and inserts row by row. |
| `data/handlogger.sqlite3` | The active HandLogger renderer opens this local store, runs schema upgrades and provides a separate export. |
| `mct_predictions` | `SupabaseStore` uses server-side REST when the app has `SUPABASE_URL` and `SUPABASE_KEY`. Remote predictions win the merge by hand key. Existence is checked separately from insertion. |
| Helena and High Stakes | `PoolStore` reuses the backend configuration for Helena players and observations and High Stakes observations and promoted hands. These are outside the shared training backup. |
| `mct_handlogger_state` | The versioned snapshot adapter and setup SQL exist. The active app does not attach that adapter in the reviewed source, despite UI text referring to Supabase sync. |

The repository lacks complete tracked schema definitions for predictions and Helena. The tracked promoted-hands SQL does not enable RLS. Verify deployed policies, uniqueness, access, backups and retention with the database owner before changes. The Streamlit host storage lifecycle is unverified. A saved-and-reopened local SQLite record does not establish durability across redeployments.

## Proposed staging contract

Use a distinct staging app and Supabase project with synthetic data, reviewed migrations, environment-scoped credentials and explicit project identity checks. CI must be credential-free and use temporary SQLite paths. Establish separate backup and restore procedures for every store. Verify stale writes, duplicate prevention and recovery on staging before any production change. Production settings, schema, credentials and records are outside MCT-002 and MCT-003.
