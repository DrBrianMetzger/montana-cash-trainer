# Development workflow

## Local checks

From a clean checkout with no local Streamlit secret file, use Python from `.python-version` and create a virtual environment. Install with `python -m pip install -r requirements-dev.txt` and run `python -m pip check`. The development constraints pin the resolved test environment. Dataset preparation workflows have separate dependencies.

Run tests with an isolated home and no production credentials. For macOS or Linux, after installing the dependencies:

```sh
test ! -e .streamlit/secrets.toml || exit 1
test_home=$(mktemp -d)
trap 'rm -rf "$test_home"' EXIT
test_python=$(command -v python)
env -i HOME="$test_home" PATH="$PATH" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHONDONTWRITEBYTECODE=1 "$test_python" -m pytest -p no:cacheprovider --collect-only
env -i HOME="$test_home" PATH="$PATH" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHONDONTWRITEBYTECODE=1 "$test_python" -m pytest -p no:cacheprovider
```

Run `python -m pytest -m acceptance` under the same isolation to reproduce the offline Streamlit checks. The pull request workflow verifies the exact PR head SHA before testing and publishes collection output and JUnit results even when tests fail. If the target changes, verify the merge candidate separately before release approval. See [test baseline](TEST_BASELINE.md).

## Proposed issue lifecycle

**Submitted → Requirements → Approved → Development → QA → Repair → Integration → Release Approval → Released.**

1. Product Architect specifies scope, assumptions, acceptance IDs and failure cases. A product owner approves requirements.
2. Software Engineer implements on a feature branch and opens a draft PR. QA independently executes the criteria on the candidate SHA and attaches evidence.
3. On a defect, QA records the expected and actual behavior, fixture, command and failing revision. The future orchestrator will return the item to Software Engineering. QA verifies the fix and reruns targeted and full regression checks. Allow at most three repair attempts per issue before human escalation. A scope or acceptance change returns to Requirements. A passing QA candidate proceeds directly to Integration.
4. Integration Engineer tests the candidate in isolated staging and records the exact deployed SHA, schema and fixture versions, and recovery evidence.
5. Release Manager requests human approval for the tested SHA. After promotion, verify health and archive release evidence. A changed candidate reruns the applicable gates.

GitHub issues, PRs and check reports can carry this state during the supervised pilot. The role files describe future orchestration. MCT-002 installs no agent runtime, staging deployment or production workflow.

## Manual repository configuration

Confirm the live deployment target, review workflow permissions, and assign approvers. Configure branch protection for `main` with pull requests, independent approval, stale-approval dismissal, and no direct pushes or force pushes. Move or retire existing push-capable jobs before enforcement. Require the PR validation check once the baseline is green and repeatable on GitHub. Configure a separate staging app and Supabase project and document production rollback before enabling release automation.

## Browser acceptance

Run the separate Playwright suite using [Browser QA](BROWSER_QA.md). The suite uses synthetic data and an isolated Streamlit process. The pull-request browser job verifies the exact candidate and publishes **mct-browser-evidence** with screenshots, diagnostics, structured observations and JUnit results. See [Design standards](DESIGN_STANDARDS.md) for the visual acceptance and reference approval criteria.

## Persistent orchestration

Use the [MCT-006 runbook](MCT-006_ORCHESTRATION_RUNBOOK.md) for the local assignment CLI, role execution and exact-head evidence. The API for a future graphical interface uses the same versioned state engine and keeps poker application data separate.
