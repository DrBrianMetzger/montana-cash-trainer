# MCT development instructions

- Read the approved issue and the relevant documents under `docs/` before editing. Confirm the target branch and start from the latest approved base. Work on a dedicated feature branch and leave unrelated changes intact.
- Use `app.py` as the primary Streamlit entry point. Preserve existing room navigation, widget/session keys, data formats, and persisted records unless the acceptance criteria explicitly change them.
- Keep poker rules and data semantics explicit. Preserve the units and uncertainty of source observations. Use the feature's existing engine and persistence boundary. Extract shared behavior only after checking that the related engines agree.
- Run tests with the Python version in `.python-version` and the dependencies in `requirements-dev.txt`. Use temporary storage and synthetic fixtures. Run acceptance tests for changed user journeys and the complete regression suite before handoff. See [development workflow](docs/DEVELOPMENT_WORKFLOW.md).
- QA independently verifies approved criteria against the candidate SHA. Developers may improve test setup, but may never weaken assertions, bypass gates, or hide failing tests to obtain a pass. Product owner and QA approval is required for changes to acceptance expectations.
- Keep secrets and private training data out of source, fixtures, logs, backups shared in issues, and test artifacts. Agents use isolated CI or staging credentials only. Production merges, deployments, and data operations require explicit human authorization.
- Report unexpected behavior to the role that owns it. An unresolved defect, ambiguous requirement, or safety boundary blocks the affected handoff.

## Definition of Done

The PR links an approved issue and maps each acceptance criterion to an independently verified result for the candidate SHA. The implementation is scoped and existing functionality and data are preserved. Required checks pass, documentation reflects the behavior, and integration and release evidence are attached as applicable. Existing baseline failures are identified explicitly and remain visible. A foundation change with a red baseline stays in draft until the responsible owners resolve the release gate.
