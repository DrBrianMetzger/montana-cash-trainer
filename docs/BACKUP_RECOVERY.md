# Backup and recovery

## Recovery sets

Collect the artifacts below as a single recovery set. The candidate provides a scoped training backup and a tested, isolated HandLogger snapshot path. The operator procedure for the remaining stores requires the approved staging or production owner account, according to the target environment.

| Store | Capture | Restore and verify |
|---|---|---|
| Local training SQLite | Use **Download local training backup**. It includes sessions, practice hands, decisions, personas, local Pluribus predictions, GTO screenshot references and image bytes, leaks and progress. | Merge into a new training database. Repeat the import and expect zero additions. Compare table counts, primary IDs, prediction hand keys, screenshot bytes and decision/session relationships. |
| HandLogger SQLite | Export room data with the HandLogger JSON control. For a restorable local copy, use SQLite's backup API into a separate file while the source is available. Include players, rooms, sessions, seats, hands, decisions and seat changes. | Keep the original database, restore the SQLite backup to a fresh isolated app path, and inspect past and open sessions, player IDs, seats, actions and board. The current portable export uses `mct-handlogger-v3.1` with seven relational tables. An isolated recovery probe hydrated those tables into clean SQLite, which is suitable for an operator rehearsal. Use the native backup for routine local recovery. The app has no general HandLogger JSON import. |
| HandLogger snapshot | Take an authorized database backup of `mct_handlogger_state`, including its primary key, version, payload and update timestamp. Use a fresh isolated project for recovery. | Restore the validated snapshot while writers are paused. Confirm a fresh app instance hydrates the winning version before resuming writes. Preserve the source and failed restore artifacts for investigation. |
| Mastery evidence and structured solver solutions | Capture the dedicated exports and verified, separately restorable copies of `mct_evidence.sqlite3` and `mct_solvers.sqlite3`. | Reopen separate restored files or import into empty stores and verify identities and counts. The solver importer can replace matching IDs, so use an empty target during rehearsal. |
| Supabase predictions, Helena profiles and observations, High Stakes observations and promotions | Use an authorized database backup or transactionally consistent export of all five tables. Capture schema, policies, constraints, IDs, foreign keys, metadata, and any configured sequences. | Use a separately provisioned target from the reviewed schema baseline. Restore parent tables before dependents, preserve IDs, verify counts and relationships, and exercise the corresponding application rooms. Local training import cannot write these remote tables. |
| Bundled and reproducible datasets | Record the app commit, input dataset revision and artifact checksums or retention references. | Restore or rebuild from the pinned inputs. Keep irreplaceable observations outside generated artifacts. |
| Disposable app state | Session selections and transient UI state are outside the recovery set. Export user-entered draft data before losing the active browser session if the room provides a draft export. | Reopen the app and verify the persisted records. |

See [Data asset inventory](DATA_ASSET_INVENTORY.md) and [MCT-005 staging plan](MCT-005_STAGING_PLAN.md) for schema and access prerequisites.

## Format contract

The local training JSON uses `format=montana-trainer-backup`, integer `version=1`, `scope=training-sqlite`, and `tables` keyed by the nine whitelisted SQLite tables. The additive scope field allows existing v1 readers to consume ordinary local payloads, and the new reader accepts older v1 files without it. The export reads all nine tables in one SQLite transaction. Restores add rows in a single transaction, preserve primary identities, and leave identical rows as-is. Conflicting IDs or unique keys, invalid records, and SQL failure abort the entire merge. No network access is needed for this path.

Some older v1 exports labeled “complete” included a projection of Supabase predictions with additional metadata columns that the old importer also rejected. Keep the original archive. Operator-assisted conversion must preserve the remote prediction metadata in a separate archive and resolve identities against a reviewed staging schema. The training importer rejects these records with a specific recovery message rather than discarding fields or partially loading the file.

For cross-store backups, the proposed versioned format is a manifest plus native per-store artifacts. The manifest should use integer version 1 and record a recovery-set ID, capture time, source environment identifier, app SHA, schema versions, and per-artifact scope, filename, SHA-256, record count, and capture outcome. Record excluded stores and incomplete captures explicitly. Store the artifacts in encrypted, access-controlled storage, separate from the application host. Configure retention and restore permissions with the owner. There is no combined import endpoint in this milestone.

## Recovery rehearsal

1. Freeze writers or take a transactionally consistent snapshot. Record the deployed SHA, scope, and schema versions. Keep the latest known-good recovery set and the current source. Do not copy a live SQLite file directly while writes are pending.
2. Verify checksums. Restore into empty, isolated targets using compatible schema and app versions. Reopen each store, compare IDs and counts, and sample relationships and payloads.
3. Repeat the local training import, inject a mid-restore failure and verify the transaction rolls back. Reopen HandLogger from the saved local database or remote snapshot and check a full synthetic hand. Test concurrent saves and unavailable transport before any cutover.
4. Capture pass/fail evidence by store. Keep writers paused during any authorized cutover. If verification fails, retain the current system and recovery artifacts and use the previous environment and app SHA according to the rollback plan. A failed restore does not authorize deletion or overwrite of existing data.

The offline tests verify a local restart, a transactional training restore, and simulated snapshot recovery. Live Supabase policies, hosted restart and redeployment retention, and restore of an actual staging environment require MCT-005.
