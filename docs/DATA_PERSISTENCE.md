# Data persistence

See the [data asset inventory](DATA_ASSET_INVENTORY.md) for storage, access, identity, concurrency, backup and loss boundaries by asset. The [acceptance criteria](PERSISTENCE_REQUIREMENTS.md) define the intended behavior. The [MCT-005 staging plan](MCT-005_STAGING_PLAN.md) covers live verification. Source and synthetic evidence are distinct from verified host behavior.

## MCT-004 design

HandLogger's default storage remains the existing local SQLite database. An opt-in staging snapshot mode uses an independent SQLite working database hydrated from the versioned `mct_handlogger_state` payload. The adapter updates only the expected remote version. A stale writer must reload and review the winner before submitting again. A connection or confirmation failure is visible to the user and does not authorize switching stores. Keep the session open while recovering an unsaved draft.

The remote mode uses a single `primary` snapshot and is appropriate for the supervised, isolated staging pilot. Snapshot size grows with history and concurrent writes to different records can still conflict because they share a version. The SQLite working state is disposable. It is not an offline queue, and it does not migrate or upload the persistent legacy SQLite file. Any later record-level migration requires reviewed constraints, user ownership, transaction boundaries, compatibility and operator recovery. [HandLogger](../handlogger.py) · [Snapshot adapter](../mct_handlogger_supabase.py) · [Tracked snapshot schema](../SUPABASE_SETUP_REV_3_9.sql)

### Staging-only configuration

| Setting | Meaning |
|---|---|
| `MCT_HANDLOGGER_STORAGE` | Environment variable. Defaults to `local`. Use `staging-snapshot` only in the approved staging app. |
| `MCT_DEPLOYMENT_ENV` | Environment variable. Must be `staging` before the staging key is read. |
| `MCT_HANDLOGGER_STAGING_PROJECT_REF` | Non-secret, approved staging project reference. The client constructs its Supabase hostname from this identifier. |
| `MCT_HANDLOGGER_PRODUCTION_PROJECT_REF` | Non-secret protected production project reference. It must differ from the staging reference. The operator must verify both references against provisioning records. |
| `MCT_HANDLOGGER_STAGING_KEY` | Dedicated server-side Streamlit secret for the approved staging project. Keep it separate from the keys read by other MCT rooms. |

Apply reviewed snapshot schema to an approved isolated project before enabling the mode. No runtime schema migration or cross-project write is part of the candidate. The configuration guard checks the supplied identifiers. The approved project references, staging key scope, host access and effective grants need operator verification. Other REST-backed rooms use the separate shared `SUPABASE_URL` and `SUPABASE_KEY` settings. Point those settings at approved staging only when those rooms are explicitly included in the staging rehearsal. [Credential gate](../mct_handlogger_supabase.py) · [Other rooms' configuration](../training_db.py)

## Backup and recovery boundaries

- **Training SQLite.** The sidebar export reads a consistent local snapshot and labels it as local only. The version 1 training format remains readable with or without the `training-sqlite` scope marker. Restore is a transactional, non-overwrite merge. Identical identities are kept and malformed records or divergent identity collisions reject the entire restore. Some historical exports projected cloud metadata into prediction rows. Preserve those originals and recover the remote data through the authorized operator path. [Training backup](../training_db.py)
- **HandLogger.** The separate relational export includes rosters, memberships, sessions, seats, hands, derived decisions and seat changes to the extent supported by the source format. Keep a dated export outside the host. The portable JSON export supports inspection and assisted recovery. Use a native SQLite backup for local recovery because the app has no HandLogger JSON importer. Recover into isolated storage and verify stable IDs, player and seat assignment, actions and board cards. See the [recovery runbook](BACKUP_RECOVERY.md). A versioned remote snapshot requires its own owner-managed backup. [HandLogger UI](../handlogger.py)
- **Mastery evidence and structured solver.** Each has a separate database and versioned application export and import. Restore the solver file into an empty recovery target because the current solver import can replace a matching solution ID. Restore the evidence ledger separately from TrainingDB before judging adaptive drill and mastery recovery. [Evidence](../hand_history.py) · [Solver](../solver_repository.py)
- **Supabase assets.** The Training SQLite export excludes remote-only rows. Helena profiles and observations, High Stakes observations and promotions, remote predictions and any configured HandLogger snapshot need operator-managed capture, an explicitly authorized restore destination and a schema-compatible rehearsal. Current tracked schema does not contain full definitions for predictions or the two Helena tables. High Stakes promotion SQL grants privileges without enabling RLS. Effective live controls, remote availability, backups and retention remain unverified. [Helena access](../helena_player_pool.py) · [Prediction access](../supabase_store.py) · [Promotion SQL](../setup_promoted_hands.sql)
- **Application drafts and reproducible inputs.** Streamlit session state is temporary. Keep original uploads or a supported application export before closing a session if the raw data is valuable. Preserve bundled inputs and provenance through Git and pinned generation inputs. [Data asset inventory](DATA_ASSET_INVENTORY.md)

### HandLogger hole-card observations

Structured hands store `hole_card_observations` version 1 in the existing `hands.parsed_json` field. The `seats` list orders records by captured seat and stores the seat number, stable `player_id`, and two ordered card slots. Each slot has one of three forms.

| Status | Payload |
|---|---|
| `observed` | A canonical card code in `card`, such as `As` |
| `inferred` | A canonical card code in `inferred_card` |
| `unknown` | Only the `status` field |

The picker requires explicit selection before a card is recorded and lets the operator mark a hole card as inferred. Structured board and hole cards share duplicate-card validation. Notes remain verbatim, including any user-authored guesses, and the existing notes-only parser still marks its output unverified. An older record without `hole_card_observations` retains its historical JSON as stored. The existing exports and snapshot restore carry the field unchanged. Decision rows retain their established action and board payload. [Card validation](../handlogger_cards.py) · [Mixed-version recovery tests](../tests/test_handlogger_card_observations.py)

## Verification levels

Local SQLite reopen verifies behavior only while the underlying file remains accessible. A fake snapshot store exercises new working connections, update acknowledgment, failed writes and concurrency without a network. Neither proves deployment durability. In live staging, verify the exact revision, environment, project identity and schema. Save synthetic assets, restart the process and redeploy to an instance with empty local storage in separate exercises, then restore a backup into an empty recovery destination. Record which stores, IDs and fields survived each gate.

The product owner and operating owners must confirm the intended users and authorization boundary, acceptable offline behavior and contention, retention and recovery objectives, and rollout and rollback authority before any production storage decision.
