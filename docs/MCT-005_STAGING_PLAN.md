# MCT-005 staging implementation plan

## Readiness and authorization

MCT-004 prepares an isolated validation environment. A local SQLite restart and a fake snapshot-store round trip are distinct from a restart or redeployment against a live, isolated Supabase project. The production durability claim remains open until the relevant deployed checks pass.

| Owner | Required decision or action |
|---|---|
| Product owner | Approve a private staging app, a distinct Supabase project and budget, which data assets must be durable, acceptable recovery point and recovery time, and who may view synthetic records and initiate recovery. Approve or defer changes to the staging app's data contract after reviewing evidence by asset. |
| Supabase administrator | Provision a dedicated staging project with a new project reference and credentials. Assign named administrator and application principals. Confirm schema migration, backup capabilities and restore destination. Approve reviewed staging migrations before application. |
| Streamlit host administrator | Provision a separate private application and restricted source target. Confirm the Python runtime, storage lifecycle, restart and redeploy controls, authentication, secret delivery and the procedure for restoring the previous application revision. Verify the target is outside production deployment automation. |
| Repository owner | Nominate staging reviewers and deployment operators. Approve the dedicated candidate target, record exact source SHA and CI evidence in the release log, and constrain staging automation to staging resources. Any change to repository settings is a separate authorized action. |
| QA, Integration and Release | QA owns expected fixture outcomes and independent sign-off. Integration executes the deployed verification and records version and environment evidence. Release requests human approval only after verified staging and recovery evidence. |

## Provisioning

1. **Project.** Create a separate Supabase project and project reference for MCT staging. Give access only to designated operators and the staging application identity. Reserve a separate disposable database or project for recovery drills when the staging dataset must be retained. Record the non-secret project reference, app URL, owners and approval record in the release log.
2. **Application.** Deploy a separate Streamlit app from the approved candidate revision with `app.py` as the entry point and the tracked Python and dependency pins. If the host deploys branches, use a dedicated staging source target that points at the approved SHA and record the commit actually served. Keep staging access limited to named reviewers and operators. Record whether local storage is ephemeral or attached to a dedicated staging volume.
3. **Credentials.** Supply the staging REST URL and server key through the staging host's secret store. Existing Supabase features read `SUPABASE_URL` and `SUPABASE_KEY`. Set the HandLogger-specific environment values and secret below and verify them before data tests. Keep schema migration credentials separate from runtime credentials. Use the narrowest grants supported by the client contract. If an existing path requires the Supabase service role, scope it to this isolated project and treat the staging app's access controls as a required boundary.
4. **Isolation.** Validate outbound project identity against an approved allowlist using non-secret project references before enabling writes. Reject mismatched app and project settings and verify an intentionally incorrect configuration fails before any write. Never put production credentials or records into staging, CI, backup fixtures, or reports. Use a separate namespace or project for destructive recovery cases. Confirm neither source pushes to the staging target nor operator actions can trigger production deployment.

### HandLogger staging settings

| Name | Location and value |
|---|---|
| `MCT_HANDLOGGER_STORAGE` | Process environment. Set to `staging-snapshot` in the dedicated staging app. The default is `local`. |
| `MCT_DEPLOYMENT_ENV` | Process environment. Set to `staging`. |
| `MCT_HANDLOGGER_STAGING_PROJECT_REF` | Process environment. Set to the approved staging project reference. The adapter constructs the REST target from this reference. |
| `MCT_HANDLOGGER_PRODUCTION_PROJECT_REF` | Process environment. The production operator supplies only the non-secret production project reference for the deny check. Both references must be distinct 20-character lowercase alphanumeric values. |
| `MCT_HANDLOGGER_STAGING_KEY` | Streamlit server-side secret. Supply a dedicated staging-project key whose principal can read, insert and perform version-qualified updates on `mct_handlogger_state`. |

Confirm that the Streamlit host can provide the requested process environment as well as server-side secrets. If it cannot, choose a staging host that supports both before enabling snapshot mode. Keep the HandLogger key separate from the key consumed by the existing Supabase features. The adapter validates project-reference shape and separation before reading its key. The operator also verifies that the staging hostname is correct and the credentials were issued by the intended project. For the existing Supabase features, validate `SUPABASE_URL` against the same approved staging reference before supplying their key. The runtime HandLogger uses one snapshot row named `primary`. Treat it as one shared staging dataset and use separate projects for independently isolated datasets. First startup can initialize a missing row from bundled seed data. It does not read or publish a persistent local HandLogger database.

## Schema and synthetic data

Derive reviewed, ordered staging migrations from the current application contracts. The tracked HandLogger snapshot SQL is a source reference for the snapshot table, version constraints and access policy. The High Stakes observations schema precedes promoted hands because of their foreign key. Deduplicate the two observation setup scripts. Review promoted-hand grants and row-level security explicitly. The repository does not ship a complete baseline for predictions, Helena profiles, or Helena observations. Obtain and review their column, key and policy contracts with the database owner without copying production data or using production credentials.

Apply reviewed migrations to the isolated empty project with a migration-specific principal. Record the migration versions and verify table ownership, columns, constraints, grants, and row-level security. Check that anonymous and unauthorized clients cannot write and that the staging application principal can perform only the required runtime operations. For HandLogger, verify that the deployed store can create a snapshot and update it only at the expected version. Verify the upstream uniqueness contract for prediction identities with a controlled retry and concurrent save. Treat a successful fresh install and a synthetic prior-version upgrade as separate gates. Enforce environment identity before applying migration scripts.

Seed deterministically with fictional records. Include a HandLogger session with stable player and hand identities, assigned seats, betting actions and board cards, a Pluribus prediction and training decision, Helena player and observation, High Stakes observation and promotion, and synthetic solver and screenshot inputs wherever the candidate supports persistent storage. Use synthetic older-format data for migrations and restore drills. Record fixture revision, per-store counts and a digest or equivalent identity manifest. Keep bundled datasets on their tracked versions. Exclude private records and credentials from the fixtures and retain recovery evidence separately from backup payloads.

## Deployment acceptance

| Gate | Required evidence |
|---|---|
| Exact candidate | Record the SHA served by the staging app, green exact-head CI, Python and dependency versions, applied migrations, and fixture revision. Check the URL resolves to staging and the runtime targets the approved staging project. |
| Restart and redeploy | Save then close the session. Reopen after process restart and separately after redeploy to a new instance with empty local storage. Check persisted IDs, player and seat assignments, betting actions, board cards and other approved user assets. Test both same-SHA restart and a reviewed successor candidate when compatibility is in scope. |
| Integrity | Verify repeated saves and concurrent writes according to the approved per-store duplicate and conflict contract. Confirm a rejected stale write leaves the winning record intact. |
| Connectivity failure | Use staging-only fault simulation. Confirm a configured remote failure is visible, a remote save is never falsely confirmed, and retry after recovery preserves record identity. Check local-only boundaries separately. |
| Compatibility | Exercise startup and user journeys for Practice Table, Helena, High Stakes, Pluribus, Adaptive Drills, and HandLogger. Note separately which assets are session-only, locally retained, or remote. |
| Recovery and access | Rehearse recovery on an empty disposable target, verify backup scope and record identities, and confirm access checks and rollback. |

Mark a gate blocked when the host or database feature needed for the test is unavailable. Approving restart evidence for one store does not establish redeployment durability or recovery for other stores.

## Recovery and rollback

1. When a migration, restore or release check fails, stop writes to the affected staging app and capture the deployed SHA, migration version, fixture revision, error, timestamp and record counts. Keep payloads and secrets out of issue and CI logs.
2. Preserve the affected staging store and export an identified, versioned backup before attempting recovery. Record its format, per-store coverage, source version, counts and checksum. Back up remote-only assets separately until a single format is verified for those stores. A local export or a platform database backup must state which stores it covers.
3. Restore into a new disposable destination. Validate the backup before writing, check identity and referential integrity after restore, and repeat the import where the store supports idempotent merge. Deliberately test a rejected or interrupted restore and verify the destination is unchanged or can resume according to the approved contract. Compare recovered records, counts and hashes against the fixture manifest, then rerun the key application paths.
4. Redeploy the last known-good SHA against a compatible schema. If the prior binary cannot safely read the current schema, keep writes paused and use a separately recovered database with its compatible schema. Avoid in-place schema rollback or irreversible operations on the original target. Switch configuration only after the approved recovery target passes verification.
5. Record elapsed recovery time, any missing writes or assets, verification evidence and the owner outcome. Release recommendation requires acceptable recovery evidence for every asset within the approved durability contract, plus explicit human sign-off.

## Exit criteria

MCT-005 is ready for release review when a private, isolated staging app and database are provisioned, candidate and schema versions are traceable, deployed checks and recovery/rollback have passed, and product and operational owners have accepted documented residual risks. MCT-004 supplies local and simulated evidence. Actual staging redeploy durability and live database policy behavior require the isolated environment above.
