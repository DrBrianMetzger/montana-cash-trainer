# MCT-005 staging implementation and provisioning

## Readiness

The repository supports a loopback Streamlit rehearsal with synthetic data and a dedicated entry point for an isolated hosted HandLogger snapshot. The hosted path needs authorized infrastructure. The local browser run, the simulated snapshot tests, and a live hosted restart or redeployment provide different evidence. Production promotion requires the hosted verification and explicit owner approval.

| Owner | External action |
|---|---|
| Product owner | Approve the staging budget, private application and Supabase project. Name authorized viewers and restore operators. Decide the durability scope and acceptable recovery point and recovery time for user records. |
| Supabase administrator | Create a new staging project with its own project reference and server key. Reserve a separate disposable target for recovery drills. Approve the schema and verify role grants and the recovery procedure. |
| Streamlit host administrator | Create a separate private application from the exact candidate. Confirm the host can retain Git metadata, run the preparation command, provide process variables and secret storage, and restrict deployment and network access to staging. |
| Repository owner | Approve the staging source target and name human release approvers. Keep the staging target outside production deployment automation. Repository setting changes require separate authorization. |
| QA, Integration and Release | QA independently verifies the approved outcomes. Integration records the deployed SHA, environment and recovery evidence. Release records the outcome and approval request. |

## Local rehearsal

From a clean Git checkout at the full candidate SHA, with the version in `.python-version` and the pinned dependencies installed, run:

```sh
candidate_sha=$(git rev-parse HEAD)
staging_storage=$(mktemp -d)
python -m mct_staging --data-dir "$staging_storage" --port 8501 --candidate "$candidate_sha"
```

Open `http://127.0.0.1:8501` and use `/_stcore/health` for the health probe on that server. Use an empty dedicated directory for each independent run and reuse the same directory to verify a local restart. Record the candidate SHA, fixture metadata and browser evidence. Use only synthetic fixtures and preserve a separate copy if the run is part of a recovery rehearsal.

## Hosted provisioning

1. **Authorize the resources.** Create a dedicated Supabase project and separately named private Streamlit application after the product owner approves the provider, access list and cost. The candidate requires a writable dedicated data directory and a clean Git checkout at the recorded full revision. The hosted entry point rejects changes to tracked files. Make the provisioned project reference and recorded candidate available to the authorized operators. Supply only the non-secret production project reference for the deny check. Keep all production credentials and records outside the staging environment.
2. **Apply the reviewed staging migration.** Use the Supabase administrator or a dedicated migration principal for `staging/migrations/001_handlogger_snapshot.sql`, only against the approved staging project. Use the migration guard described below. Verify the table, positive version check, row-level security, denied anonymous and authenticated writes, and the dedicated HandLogger server key's read, insert and version-qualified update behavior. Record the migration revision and project identity without values for any credential.
3. **Prepare the application data directory.** Use a newly allocated absolute directory outside production storage and the application checkout. Before adding any checkout-local `.streamlit/secrets.toml`, initialize the synthetic local working data and marker with `python -m mct_staging --prepare-only --data-dir /absolute/dedicated/staging-directory --candidate "$candidate_sha"`. Run the command for the current checkout and provision a newly prepared directory for fresh-deploy verification. Never reuse a production state directory.
4. **Configure the private app.** Use the pinned Python version and dependencies, the clean candidate checkout as the working directory and `staging_app.py` as the Streamlit entry point. Apply the process variables and secret below. Use `python -m streamlit run staging_app.py --server.headless=true --browser.gatherUsageStats=false` behind the private host routing. The app reports the approved environment and full SHA. Missing or mismatched settings block room initialization even if Streamlit's process health endpoint responds. Confirm that the host can enforce an egress policy for the approved staging Supabase project and that the app identity cannot reach production.
5. **Record startup and deploy evidence.** Record app URL, exact SHA, project reference, fixture revision, reviewed migration, named approvers and CI run. Validate the health endpoint and visible environment identity, open HandLogger, and verify the existing external-service rooms remain unconfigured. Run the deployment acceptance gates before release review.

### Process environment and server secret

| Name | Required value in the hosted staging app |
|---|---|
| `MCT_DEPLOYMENT_ENV` | `staging` |
| `MCT_STAGING_MODE` | `supabase` |
| `MCT_STAGING_DATA_DIR` | Absolute dedicated path prepared for this candidate. |
| `MCT_STAGING_CANDIDATE_SHA` | Full SHA matching the Git checkout. |
| `MCT_HANDLOGGER_STORAGE` | `staging-snapshot` |
| `MCT_HANDLOGGER_STAGING_PROJECT_REF` | Approved staging project reference. The adapter derives the server hostname from this value. |
| `MCT_HANDLOGGER_PRODUCTION_PROJECT_REF` | Non-secret production project reference used to reject the production target. It must differ from the staging reference. Both must be 20 lowercase alphanumeric characters. |
| `MCT_HANDLOGGER_STAGING_KEY` | Streamlit server-side secret issued for the staging project. Keep it in the host secret store and verify its effective HandLogger permissions. |

Leave `SUPABASE_URL` and `SUPABASE_KEY` unset in both process environment and app secrets. The hosted candidate validates the dedicated HandLogger configuration. Helena, High Stakes, and Pluribus external persistence are outside this isolated hosted schema. An operator may authorize a separate future rehearsal with reviewed schemas if these stores are in the product owner's durability scope. The HandLogger adapter holds its shared staging state in one snapshot row named `primary`. Use separate staging projects for independently isolated datasets. A fresh remote working connection never uploads an existing persistent local database.

### Migration, schema, and fixtures

From the candidate checkout, explicitly validate the actual Supabase target with the operator. Use the approved PostgreSQL client, trusted root certificate for hostname verification, and staging database password via a protected `PGPASSFILE` or a prompt. Set the four process variables `MCT_DEPLOYMENT_ENV=staging`, `MCT_STAGING_MODE=supabase`, and the staging and protected project references from the table. Run:

```sh
python -m mct_staging --apply-handlogger-schema
```

The command derives `db.<staging-ref>.supabase.co:5432` and connects as staging `postgres` with TLS hostname verification. Remove `PGSERVICE`, `PGSERVICEFILE`, `PGHOSTADDR`, `PGPASSWORD` and `PGOPTIONS` before invoking it. Ensure the migration host has approved network reachability to the direct database endpoint. If it cannot use that endpoint, stop and have the owner approve a compatible network arrangement. The SQL runs in a transaction, restricts the table to the single `primary` row, enables row-level security, and grants `SELECT`, `INSERT` and `UPDATE` to the staging project's `service_role`. It stops if the target table exists. Inspect an existing table before planning a migration. Apply only reviewed staging schema files with the guarded launcher. Existing production-oriented setup scripts are source references. Keep migration credentials separate from app credentials. Test denied operations with unauthorized roles and verify that the staging app key performs only the required runtime operations. If the provider requires a broad service role for the current adapter, scope it to the dedicated project, keep app access private, and record the grant limitation.

Initialize a synthetic fixture with stable, fictional player and hand identities, assigned seats, betting actions and board cards. Record fixture revision, per-store counts and a checksum or equivalent identity manifest. Use synthetic older-format records to test compatibility. Keep bundled datasets at tracked versions. The hosted schema gate covers the HandLogger snapshot. Additional remote prediction, Helena, High Stakes and other store coverage requires verified contracts and further authorized staging work.

## Deployment acceptance

| Gate | Required evidence |
|---|---|
| Isolation and candidate | Prove the private app serves the exact approved SHA and can authenticate only to the approved project. Check that a missing config and production-reference match fail before a staging key is used or a record is written. Record pinned dependency, CI, migration and fixture versions. |
| Local vs hosted recovery | Reopen a local run on the same directory to verify same-file restart. Separately verify the fake snapshot-store recovery. For hosted evidence, save a synthetic hand, independently restart the process and redeploy to a fresh instance with empty working storage, and compare the durable ID, player, seats, actions and board. |
| Integrity and availability | Exercise repeated saves and stale concurrent writes. Verify the winner remains intact and unauthorized writes fail. Simulate staging connectivity failure and verify the app reports unconfirmed remote saves and retains the active draft for retry. |
| Browser acceptance | Run desktop and mobile smoke and interaction checks and bind screenshots and diagnostics to the candidate and viewport. Store approved reference images only after independent visual review and explicit owner approval. |
| Recovery | Restore into an empty separately authorized target and repeat the key application paths. Check stable identities, duplicate behavior, restoration of expected fields, access boundaries and rollback. |

Mark a gate blocked when the provider feature, project, schema or evidence is unavailable. Passing offline tests permits review of the repository candidate while the external gates remain open.

## Recovery and rollback

1. Pause affected staging writers. Record the app SHA, fixture revision, migration version, failing check, time and counts. Preserve the original staging store and its recovery evidence.
2. Capture the named scoped backups from the [recovery procedure](BACKUP_RECOVERY.md). Verify format, scope, checksums and per-store counts. Capture remote-only records separately if they are within the authorized exercise. Store secret material outside backup manifests and avoid private data in CI artifacts.
3. Restore into a separate empty target with a compatible schema and application revision. Verify IDs, relationships, counts and payloads. Repeat the import if the format supports idempotent merge. Deliberately exercise a rejected or interrupted restore on the disposable target and verify atomicity or the approved recovery policy.
4. Restore the last known-good candidate and its compatible schema. If the previous application cannot read the current schema, keep writers paused and use a separately recovered destination. Change the app's configuration only after the recovered environment passes the identity and behavior checks. Preserve the original data and avoid in-place destructive rollback.
5. Compare elapsed recovery time and lost-write evidence against the owner's targets. Record who approved the recovery, when writers resumed, and whether the rollout is ready for human release review.

## Exit criteria

External staging is ready when the private Streamlit app and Supabase project are provisioned, the candidate and approved schema are traceable, the deployed restart, fresh-redeploy and recovery checks pass, and owners accept the remaining risks. An offline green result cannot establish hosted persistence or effective provider grants.
