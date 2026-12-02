# Transfer the encrypted MCT-007 checkpoint

The approved recovery workflow is at audit sequence 32. Its current encrypted checkpoint and checksum are staged in the private Cloud workspace. The previous release-hold pair remains available for rollback. Both pairs passed checksum verification in Cloud. Durable receipt requires operator confirmation.

1. Open the current Cloud terminal through authorized workspace access. Use the file-transfer feature if your client provides one. Copy `MCT-007-release-verification.checkpoint.gpg` and `MCT-007-release-verification.sha256` from `/workspace/shared/downloads/MCT-007/` to an encrypted local volume or existing private storage. Keep the two filenames together.
2. With an authenticated Cloud terminal and clipboard available, use the command below as a fallback. Copy only the output to a local file named `mct-007-transfer.b64`. The encoded archive contains ciphertext and its checksum.

```sh
tar -C /workspace/shared/downloads/MCT-007 -czf - \
  MCT-007-release-verification.checkpoint.gpg \
  MCT-007-release-verification.sha256 | base64 -w0
```

3. On the operator device, use a new private directory on the chosen durable store. For the clipboard method, decode the saved text file and extract the two named files there. Linux commands follow.

```sh
umask 077
mkdir -m 700 /path/to/private/mct-007
cd /path/to/private/mct-007
base64 --decode /path/to/mct-007-transfer.b64 | tar -xzf - \
  MCT-007-release-verification.checkpoint.gpg \
  MCT-007-release-verification.sha256
sha256sum -c MCT-007-release-verification.sha256
```

4. Retrieve the passphrase separately via the authorized Cloud terminal and save it directly in the operator password manager. The operator-only recovery directory has a separate `transfer-passphrase` file. Keep its contents out of chat, GitHub and the checkpoint storage directory. For a recovery check, enter the passphrase at the GnuPG prompt in a private location.

```sh
gpg --output MCT-007-release-verification.checkpoint \
  --decrypt MCT-007-release-verification.checkpoint.gpg
python -m orchestration checkpoint-validate MCT-007-release-verification.checkpoint
```

Run the validation command from a checkout of the repository and pass the absolute checkpoint path if needed. Report receipt only after checking the stored copy. [Checkpoint restoration runbook](../../MCT-006B_CHECKPOINTS.md)
