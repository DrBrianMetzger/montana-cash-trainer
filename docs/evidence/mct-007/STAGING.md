# MCT-007 isolated hosted staging

Use an existing private host with Python 3.12.14 and authenticated HTTPS routing. The local-mode staging launcher prepares synthetic SQLite data and starts Streamlit with a clean process environment. The host operator must allocate an empty directory and route the private app to its loopback listener. A dedicated Supabase staging project is only needed for a separate hosted snapshot durability exercise.

From a dedicated checkout on the staging host:

```sh
git fetch origin mct-002-development-foundation
mct_candidate=b4c947fa2e18e41d08acc3680881d8e45a20b5ec
git switch --detach "$mct_candidate"
test "$(git rev-parse HEAD)" = "$mct_candidate"
test ! -e .streamlit/secrets.toml
test "$(python3.12 --version)" = 'Python 3.12.14'
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
umask 077
mct_staging_data=$(mktemp -d "$PWD/../mct-007-staging.XXXXXX")
.venv/bin/python -m mct_staging --data-dir "$mct_staging_data" \
  --candidate "$mct_candidate" --port 8501
```

The operator configures the existing private HTTPS proxy for `127.0.0.1:8501` and restricts it to approved reviewers. In another host shell, check `curl --fail http://127.0.0.1:8501/_stcore/health`. In the authenticated app, verify the full candidate SHA and local staging banner, exercise the synthetic HandLogger flow, and reopen the same synthetic hand after a process restart using the same directory. Record the app URL, SHA, fixture, test result, and the operator who verified them. Keep production environment variables, credentials, volumes, and Supabase connections out of staging.

This procedure verifies an isolated hosted SQLite instance. A fresh host with an empty directory starts with synthetic data. Shared persistence across hosts requires the separately approved staging-snapshot procedure. No hosted staging endpoint was provisioned or verified for this review. [Repository provisioning and recovery plan](../../MCT-005_STAGING_PLAN.md)
