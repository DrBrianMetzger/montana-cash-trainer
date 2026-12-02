# MCT-006B workflow checkpoints

Use a checkpoint to move the SQLite orchestration ledger and its matched agent spool between operator-controlled workspaces. Keep the ledger, spool, bundles, encryption keys and local operator configuration outside the application checkout. Use the local orchestration runbook for normal assignment operations and role handoffs. [MCT-006 orchestration runbook](MCT-006_ORCHESTRATION_RUNBOOK.md)

## Checkpoint format

Version 1 is a ZIP file. The archive permits up to 4,096 members and 128 MiB of uncompressed content, including the manifest. Each spool message is limited to 1 MiB. The inspection and validation commands verify the archive without creating a restored workspace.

| Manifest field | Meaning |
|---|---|
| `format_version` | Integer format version, currently 1 |
| `spool_id` | Stable UUID in 32-character lowercase hexadecimal form |
| `spool_path_sha256` | Digest of the source spool's resolved filesystem path |
| `database_sha256` | SHA-256 of the logical SQLite state encoded with the same canonical JSON rules as the checkpoint ID |
| `assignments` | Assignment IDs mapped to their `audit_sequence` and operation IDs in `operations` |
| `files` | Payload member names mapped to their `bytes` and `sha256` values |

The checkpoint ID is the SHA-256 of the manifest encoded as UTF-8 JSON with sorted keys, compact separators, ASCII escaping and no trailing newline. The ledger records this ID as `checkpoint_sha256` when a human reattaches the spool. The logical database state uses the keys `assignments`, `operations` and `audit` with the full table rows ordered by assignment ID, operation ID, and assignment ID plus audit version, respectively.

| Member | Contents |
|---|---|
| `manifest.json` | Version, scope, provenance and payload checksums |
| `workflow.sqlite` | Consistent SQLite backup of workflow state, assignment and operation linkage, requirements revisions, approvals, handoffs, defects, repair history, evidence references and audit sequence |
| `spool/.spool-id` | Stable spool UUID |
| `spool/<operation_id>/request.json` | Published request, when present |
| `spool/<operation_id>/response.json` | Published response, when present |
| `spool/<operation_id>/started` | Command invocation reservation, when present |

Each checkpoint contains the complete source workflow database and its matched spool. Export can initialize a stable marker for a legacy path-bound spool after verifying that its operation records match the ledger. A legacy active command with neither a reservation marker nor a response requires reconciliation before export because its launch history is uncertain. Use a dedicated ledger and spool when assignment scope must be isolated. Keep credentials, application or production data and unrelated files outside the source workflow. Use the same repository revision to export and import. Review the format and repository migration instructions before restoring with a different revision. Checkpoint operations use POSIX directory locks (`flock`). Use a private local Linux workspace with a filesystem that honors those locks and supports atomic publication. Keep the SQLite database and spool owned by the operator. Verify platform and filesystem compatibility before attempting restoration elsewhere.

## Operator commands

Run from the repository checkout. Set `MCT_ORCHESTRATION_DB`, `MCT_ORCHESTRATION_SPOOL`, `MCT_ORCHESTRATION_CONFIG`, `CHECKPOINT_FILE` and `RESTORE_WORKSPACE` to private absolute paths. The export path should be a new file. The destination workspace should be a new directory under an existing private parent directory. Set `OPERATOR_ID` to a human identity authorized in the trusted local configuration, and `ASSIGNMENT_ID` to the existing assignment.

```sh
umask 077
python -m orchestration --db "$MCT_ORCHESTRATION_DB" \
  checkpoint-export --spool "$MCT_ORCHESTRATION_SPOOL" --checkpoint "$CHECKPOINT_FILE"
python -m orchestration checkpoint-inspect "$CHECKPOINT_FILE"
python -m orchestration checkpoint-validate "$CHECKPOINT_FILE"

# Record the verified manifest ID separately from the checkpoint.
python -m orchestration checkpoint-inspect "$CHECKPOINT_FILE" > "$CHECKPOINT_FILE.manifest.json"
python -c 'import hashlib, json, sys; value = json.load(sys.stdin); print(hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest())' \
  < "$CHECKPOINT_FILE.manifest.json"

python -m orchestration --config "$MCT_ORCHESTRATION_CONFIG" \
  checkpoint-import "$CHECKPOINT_FILE" --workspace "$RESTORE_WORKSPACE" \
  --human "$OPERATOR_ID" --reason "Restore the authorized checkpoint"

restored_db="$RESTORE_WORKSPACE/workflow.sqlite"
restored_spool="$RESTORE_WORKSPACE/spool"
python -m orchestration --db "$restored_db" inspect "$ASSIGNMENT_ID"
python -m orchestration --db "$restored_db" handoffs "$ASSIGNMENT_ID"
```

Import restores the ledger and spool and records a `spool_reattached` event per assignment under the authorized operator identity. The event records the old and new path digests, stable spool ID, checkpoint digest and checksums of the restored delivery records. Import expires any active lease so that the next claim safely reuses the original operation ID. The first executor binding pins the assignment to the spool across subsequent operations. An identical reimport into an unchanged destination leaves the audit sequence unchanged. A checkpoint and existing workspace with different history require operator review. Keep both copies for comparison.

For an existing database whose history exactly matches the checkpoint, use the same validated checkpoint to attach its matched spool after an intentional move. First stop runners and set `MOVED_SPOOL` to the new private path.

```sh
python -m orchestration --db "$MCT_ORCHESTRATION_DB" \
  --config "$MCT_ORCHESTRATION_CONFIG" checkpoint-reattach "$CHECKPOINT_FILE" \
  --spool "$MOVED_SPOOL" --human "$OPERATOR_ID" --reason "Moved the matched delivery spool"
```

After comparing the restored state with the cutover record, use the normal approval and resume commands. Apply the approval step only when the assignment is awaiting that gate and the identified human has actually authorized the recorded revision. Preserve the original executor mode for an unfinished operation. The example uses a supervised spool.

```sh
python -m orchestration --db "$restored_db" --config "$MCT_ORCHESTRATION_CONFIG" \
  approve "$ASSIGNMENT_ID" requirements --human "$OPERATOR_ID" \
  --reason "Approved the verified requirements revision"
python -m orchestration --db "$restored_db" --config "$MCT_ORCHESTRATION_CONFIG" \
  resume "$ASSIGNMENT_ID" --spool "$restored_spool" --executor spool
```

## Save to private storage

The current Codex Cloud environment provides temporary execution storage. No private file store or persistent mount was verified, and the linked GitHub repository is public. Use an existing operator-controlled encrypted device or private account outside the execution environment. Manual transfer is required when the destination session has no connection to that storage. Keep all checkpoint versions and private manifests outside Git, public PRs and CI artifacts. Keep several versions and identify the latest authorized checkpoint in your private records. Use the assignment ID, recorded sequence and checkpoint ID from the manifest. Confirm that the copy can be retrieved before retiring the source workspace.

Export in a private directory with `umask 077`. Inspect the scope and keep approved, sanitized workflow material in the source ledger and spool. The bundle retains the stored workflow records verbatim. Review request text, role results and audit evidence for secrets or production content before exporting. Store evidence references in the workflow and retain any referenced private evidence separately under its existing access controls.

For manual transfer, use GnuPG with the operator's existing public encryption key. On the operator's device, export just the public key and independently record the fingerprint.

```sh
gpg --fingerprint "$RECIPIENT_FINGERPRINT"
gpg --armor --export "$RECIPIENT_FINGERPRINT" > checkpoint-recipient.asc
```

Supply that public key file to the source session and set `PUBLIC_KEY_FILE` to its attachment path. Keep the private key on the operator's device. In the source session, compare the imported fingerprint against the independently recorded fingerprint before encryption.

```sh
umask 077
checkpoint_keyring=$(mktemp -d)
gpg --homedir "$checkpoint_keyring" --import "$PUBLIC_KEY_FILE"
gpg --homedir "$checkpoint_keyring" --fingerprint "$RECIPIENT_FINGERPRINT"
```

After verifying the displayed fingerprint, encrypt the bundle to that fingerprint using the temporary keyring.

```sh
gpg --homedir "$checkpoint_keyring" --trust-model always \
  --output "${CHECKPOINT_FILE}.gpg" --encrypt \
  --recipient "$RECIPIENT_FINGERPRINT" "$CHECKPOINT_FILE"
```

Use the source session’s authenticated file download to save the `.gpg` file on the operator-controlled encrypted volume or to upload it to the private storage account. If file download is unavailable, arrange transfer with the operator before ending the source session. Limit access to named recovery operators, require MFA where supported and disable public sharing links. Keep the decryption key in the operator's existing key store with a protected recovery backup. To retrieve, download the encrypted copy to an authorized device and decrypt into a private directory.

```sh
umask 077
gpg --output "$CHECKPOINT_FILE" --decrypt "${CHECKPOINT_FILE}.gpg"
```

Attach the decrypted bundle only to an authorized, private destination session if its workflow-state handling has been approved. Keep the ciphertext in storage and retain the checkpoint ID through the operator's trusted records so the destination can verify it independently. SHA-256 detects inconsistent bytes and supports this comparison. Operator control of the source, transfer and expected checkpoint ID establishes provenance. Reproduce the local operator configuration separately from its approved source, including the human allowlist and matching role identities. Obtain scoped integration credentials through the approved mechanism when a later stage needs them.

## Cutover and interrupted work

1. Stop source runners and agents writing to the spool. Reconcile workers that may have acted externally, then export and record the checkpoint ID and latest audit sequence. Keep the original files as a private recovery copy.
2. Record which location is now the sole active workspace. Across isolated machines the stores cannot coordinate leases after copying. Keep the old copy offline or read-only. Before a later cutover, stop the active workspace and take a new checkpoint.
3. Verify the retrieved bundle and compare its identity to the cutover record before restoring. If local history has advanced or a different history occupies the restore destination, preserve both and have the authorized operator determine which history is authoritative. Keep the progressed workspace for investigation.
4. Inspect the assignment and identify any pending operation before resuming. Preserve the original operation ID and executor mode for an in-flight operation. If a command invocation may already have run, check the worker result and external systems for its actual effects. Publish an existing verified response through the normal `respond` path. Use `unblock --reconciled` only for an explicitly blocked operation after verifying the outcome or confirming the absence of effects. Escalate if the outcome remains unknown. Keep the invocation marker and the audit trail intact.
5. Record any gate approval from the authorized human in the active workspace against the restored criteria and candidate. If the next gate depends on GitHub or staging, use the existing exact-head evidence procedure.

Delivery can stop after the ledger records a file digest and before the spool file is durably present. A missing or mismatched journaled file blocks the affected operation. Recover the exact bytes from a trusted copy, verify them against the recorded digest and then resume through the usual command. If those bytes cannot be recovered, escalate to the workflow owner with the known operation ID and verified external effects. Preserve the audit and reservation marker as evidence.

A command reservation survives `unblock --reconciled`. Publish a verified response for the same operation or escalate to the workflow owner for an authorized recovery decision.

## Cross-session verification

Use only a synthetic assignment and synthetic evidence for this exercise. The recovery acceptance tests supply a sample request, Product Architect response and local operator configuration. [Synthetic recovery fixtures](../tests/test_orchestration_checkpoint.py)

1. In environment A, record the environment ID and exact repository commit. Create one synthetic assignment and complete its Product Architect handoff. Stop at the requirements approval gate. Record the assignment ID, revision and criteria digest, latest audit sequence, and Product handoff operation ID. Export, validate and save the checkpoint to the chosen durable location.
2. End environment A. Start an independently provisioned Codex execution environment B and record its different environment ID. Check out the same commit there, retrieve the saved bundle through the operator's storage and verify its expected ID. Restore into a fresh directory at a different path and complete the authorized spool reattachment.
3. Verify the original assignment ID, requirement revision and digest, audit events, handoff and approvals. Apply one authorized requirements approval and resume to the Software Engineer with the restored workflow. Record the next operation ID and confirm the completed Product handoff was not delivered again.
4. Using disposable restore destinations, confirm that a corrupted bundle, conflicting checkpoint against an existing destination, and older checkpoint against progressed history are rejected. Confirm that an identical import into an unchanged destination adds zero events. Restore an interrupted command operation with a recorded invocation marker and confirm that it does not run again.
5. Record the environment IDs, exact commit and checkpoint ID, outcomes, and audit sequence before and after. Report a directory relocation within one environment as a local restore check. Cross-session verification requires a completed transfer between the two environments.

## Recover the existing MCT-007 assignment

Obtain the existing MCT-007 review intake, the authoritative requirements and applicable revisions supplied by the Product Owner, and the original private ledger and matched spool or a verified checkpoint. The pilot plan gives context and proposed criteria. Use the owner’s records to determine the approved criteria and decisions. [MCT-007 feature pilot plan](MCT-007_FEATURE_PILOT_PLAN.md)

1. Compare the intake and authoritative requirements with the restored assignment identity, branch and PR scope, requirements revision and digest, approval records, latest handoff, and any pending operation.
2. If the original ledger and spool still exist, use those files to export from the authoritative source. If a verified checkpoint already exists, restore it. For a revision discrepancy, have the Product Owner resolve it through the existing requirements revision and approval flow when the current gate permits it. Preserve the existing history and evidence of the discrepancy.
3. Reconcile an interrupted handoff against its actual runner and external evidence before resuming the same assignment. If evidence or the stored state is unavailable, retain the review intake and any verifiable artifacts and escalate to the Product Owner. A missing ledger, spool record, approval or handoff cannot be reconstructed from proposed criteria or inferred from a PR.
4. Resume only the authorized next operation after the portability work and the assignment's gates are verified. Production changes and promotion require their own recorded authorization.
