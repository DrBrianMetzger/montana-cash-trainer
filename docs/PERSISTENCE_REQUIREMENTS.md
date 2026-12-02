# MCT-004 persistence requirements

## Data classes and recovery expectations

| Class | Examples | Expected lifecycle |
|---|---|---|
| Disposable session state | Widget selections, previews, simulations in progress and uncommitted drafts | Survives Streamlit reruns where needed. Restart recovery for drafts remains a product decision. A draft stays available after a reported save failure while its session is open. |
| Reproducible training assets | Bundled Pluribus index, Helena sample statistics, validation reports and High Stakes seed | Tied to a repository revision and generation inputs. Recover by restoring the versioned artifact or rebuilding from documented sources. Promoted hands derived from personal observations are user records. |
| Irreplaceable user records | HandLogger hands and rosters, observations, promotions, predictions, training history, solver notes and uploaded screenshots | Preserve stable identities and associations. Configure durable storage, establish a backup and restore procedure, and verify recovery before relying on the store across deployments. |

## Acceptance criteria

1. **AC-1 — Recovery across application connections.** A remotely confirmed HandLogger save can be recovered in a newly initialized app connection using the same hand ID, session, player and seats, plus the recorded betting actions and board. A local-only session visibly identifies the storage mode and local file lifecycle risk. A staging app restart and redeployment are separate acceptance scenarios.
2. **AC-2 — Stable identity and retries.** A retry of the same logical save creates one hand and one set of derived decisions. A separately recorded hand can contain identical cards or notes and still have its own ID. Repeated imports of identical records preserve IDs and do not create extra rows. A different payload with the same identity raises a conflict on supported restore paths.
3. **AC-3 — Conflict and outage reporting.** Two clients that start from one remote version cannot silently overwrite each other. A stale writer can refresh and review the winner. If the service is unavailable or a response is ambiguous, the app communicates that remote saving was unconfirmed and keeps the in-session draft available. Show remote success only after confirmation. A configured remote mode does not silently switch to local storage.
4. **AC-4 — Existing data compatibility.** Existing local SQLite records and supported backup formats remain recoverable. Remote-mode startup cannot replace the persistent local file or silently publish it to a new remote project. Changing store, project, or schema requires an operator-reviewed cutover and rollback plan.
5. **AC-5 — Backup scope and safe restore.** Each export identifies contents, exclusions and format version. A supported restore validates its input, preserves identities, rejects conflicting or malformed records without partial changes, and survives repeat imports. Document excluded stores, unsupported formats and manual recovery steps. Use the word “complete” only for a verified export of the full scope it claims.
6. **AC-6 — Store-level operating contract.** For each persistent store, identify its owner, storage ownership boundaries, connectivity and durability assumptions, backup and restore coverage, duplicate rules, concurrency model and unrecovered data risks. Record owner approval gates for storage migration and production promotion.
7. **AC-7 — Independent verification.** QA records separate evidence for local restart, fake-remote reconnection, rollback, and live staging restart and redeployment. Integration runs the complete regression suite and verifies the exact candidate in GitHub CI. Live durability remains pending until exercised on an isolated deployed environment.

## Architecture decision

Reuse the HandLogger versioned snapshot adapter as a limited transitional remote mode. The snapshot stores a coherent SQLite-shaped data set and compare-and-swap gives a straightforward whole-store conflict boundary. Use isolated, fresh SQLite working state in remote mode. Preserve the current independent local mode and its on-disk records. Keep previously deployed instances on their existing storage unless an operator intentionally changes configuration.

| Option | Suitable use | Tradeoff and boundary |
|---|---|---|
| Whole snapshot with compare-and-swap | Isolated staging and low-concurrency validation of HandLogger | Atomic remote state and straightforward recovery. One writer advances the whole version, so even disjoint edits can conflict. Snapshot reads, writes and serialization grow with total history. |
| Record-level remote persistence | Future multi-user or high-volume service | Can enforce row ownership and narrower write conflicts. Requires reviewed schema, constraints, migrations, identity and access rules, backup design, and an atomic hand-plus-decisions operation. |
| Persistent SQLite local mode | Single instance on an operator-managed persistent disk | Works while the local file is accessible. Process reload can be verified independently of host redeployment. Shared files alone do not establish remote durability or cross-device consistency. |
| SQLite working state in remote mode | Reuse existing relational SQLite queries and validation | Hydrate from confirmed remote state without overwriting the legacy file. Treat it as working state. Fail visibly when remote confirmation is unavailable. |
| Offline queue and later synchronization | Possible future requirement if offline operation is confirmed | Needs persistent device storage, idempotent operation keys, conflict resolution and clear sync status. Do not promise offline remote-mode saves in MCT-004. |

A global snapshot row is an isolation boundary only when the environment itself is restricted to the intended owner. Production users and ownership, offline needs, retention, acceptable data loss and recovery time, and concurrency targets require product owner confirmation before a production storage decision.

## Release boundaries

The first release candidate for this assignment is the draft development PR and its automated evidence. Document any isolated live staging prerequisites without configuring a deployed project. The data asset inventory and backup procedure define the work that remains for stores outside the implemented HandLogger and training backup paths. Production durability remains pending for any store that has not passed a deployment and recovery rehearsal in staging.
