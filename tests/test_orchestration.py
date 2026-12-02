"""Independent, offline acceptance tests for the persistent orchestrator."""

import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from orchestration.core import Store, WorkflowError
from orchestration.execution import CommandExecutor, ExecutionAmbiguous, SpoolExecutor, drive


ASSIGNMENT = "MCT-006-QA"
BRANCH = "mct-002-development-foundation"
BASE = "a" * 40
CANDIDATES = [unit * 40 for unit in "bcdef"]
PRODUCT = "product_architect"
ENGINEERING = "software_engineer"
QA = "qa_engineer"
INTEGRATION = "integration_engineer"
RELEASE = "release_manager"
ACTORS = {role: f"qa-fixture-{role}" for role in (PRODUCT, ENGINEERING, QA, INTEGRATION, RELEASE)}
OPERATOR = "qa-fixture-human"
CRITERIA = [{"id": "AC-1", "description": "Record the same handoff after restart."}]


def submit(store, **kwargs):
    return store.submit(
        ASSIGNMENT, "Verify recovery with a synthetic workflow.", BRANCH,
        issue=2, pr=1, base_sha=BASE, **kwargs,
    )


def claim(store, role, *, actor=None, worker="qa-fixture-runner", **kwargs):
    task = store.claim(ASSIGNMENT, worker, actor or ACTORS[role], **kwargs)
    assert task is not None
    assert task["role"] == role
    return task


def response(task, *, candidate=None, result="pass", details=None, evidence=None):
    sha = candidate if candidate is not None else task["input"].get("candidate_sha")
    if evidence is None and task["role"] in (QA, INTEGRATION, RELEASE):
        evidence = [{"kind": "test", "ref": "artifacts/synthetic-junit.xml", "candidate_sha": sha}]
    return {
        "assignment_id": ASSIGNMENT,
        "role": task["role"],
        "candidate_sha": sha,
        "criteria_digest": task["input"].get("criteria_digest"),
        "work_performed": "Evaluated the synthetic acceptance case.",
        "evidence": evidence or [],
        "result": result,
        "next_action": "Hand off according to the persisted workflow.",
        "blockers": [],
        "details": details or {},
    }


def finish_requirements(store):
    task = claim(store, PRODUCT)
    store.complete(task["token"], response(task, details={"criteria": CRITERIA}))


def engineering_passes(store, candidate):
    task = claim(store, ENGINEERING)
    store.complete(task["token"], response(task, candidate=candidate))
    return task


def verify_qa(store, *, passes=True):
    task = claim(store, QA)
    details = {"criteria_results": {"AC-1": "pass" if passes else "fail"}}
    if not passes:
        details["defects"] = [{
            "criterion_id": "AC-1",
            "expected": "A single recovered handoff.",
            "actual": "The synthetic candidate lost its recorded handoff.",
            "reproduce": "Open the fixture store after an interrupted command.",
        }]
    store.complete(task["token"], response(task, result="pass" if passes else "fail", details=details))
    return task


def state(store):
    return store.get(ASSIGNMENT)["state"]


@pytest.fixture
def workflow(tmp_path):
    path = tmp_path / "orchestration.sqlite3"
    return Store(path), path


def test_requirements_and_material_approvals_gate_engineering(workflow):
    store, _ = workflow
    material_gates = ("sensitive_data", "database_schema", "paid_spend", "scope_change")
    submit(store, required_gates=material_gates)
    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "release", OPERATOR, candidate_sha=CANDIDATES[0])
    finish_requirements(store)
    assert state(store) == "awaiting_requirements_approval"
    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "requirements", ACTORS[PRODUCT])
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    for gate in material_gates:
        assert store.claim(ASSIGNMENT, "qa-worker", ACTORS[ENGINEERING]) is None
        store.approve(ASSIGNMENT, gate, OPERATOR)
    engineering_passes(store, CANDIDATES[0])
    assert store.get(ASSIGNMENT)["candidate_sha"] == CANDIDATES[0]


def test_claim_recovery_exclusive_lease_and_durable_handoff(tmp_path):
    now = [1700000000]
    path = tmp_path / "persistent.sqlite3"
    first = Store(path, clock=lambda: now[0])
    submit(first)

    def contender(worker):
        try:
            return Store(path, clock=lambda: now[0]).claim(ASSIGNMENT, worker, ACTORS[PRODUCT], lease_seconds=10)
        except WorkflowError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        claims = list(executor.map(contender, ("worker-one", "worker-two")))
    claimed, = [result for result in claims if result is not None]
    now[0] += 20
    reopened = Store(path, clock=lambda: now[0])
    current = claim(reopened, PRODUCT, lease_seconds=10)
    assert current["operation_id"] == claimed["operation_id"]
    assert current["token"] != claimed["token"]
    assert current["reclaimed"]
    result = response(current, details={"criteria": CRITERIA})
    with pytest.raises(WorkflowError):
        reopened.complete(claimed["token"], result)
    reopened.complete(current["token"], result)
    latest = Store(path, clock=lambda: now[0])
    assert state(latest) == "awaiting_requirements_approval"
    assert latest.get(ASSIGNMENT)["criteria"] == CRITERIA
    history = latest.history(ASSIGNMENT)
    try:
        latest.complete(current["token"], result)
    except WorkflowError:
        pass
    assert latest.history(ASSIGNMENT) == history


def test_failed_qa_routes_repairs_and_budget_stops_fourth_repair(workflow):
    store, _ = workflow
    submit(store)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)

    for repair_number, revision in enumerate(CANDIDATES[:4]):
        engineering_passes(store, revision)
        verify_qa(store, passes=False)
        assert store.get(ASSIGNMENT)["repair_attempts"] == repair_number

    assert state(store) == "blocked"
    assert store.claim(ASSIGNMENT, "qa-worker", ACTORS[ENGINEERING]) is None
    assert store.get(ASSIGNMENT)["criteria"] == CRITERIA


def test_independent_qa_rejects_actor_reuse_mismatch_and_scope_change(workflow):
    store, _ = workflow
    submit(store)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    engineering_passes(store, CANDIDATES[0])

    with pytest.raises(WorkflowError):
        store.claim(ASSIGNMENT, "qa-worker", ACTORS[ENGINEERING])
    task = claim(store, QA)
    valid = response(task, details={"criteria_results": {"AC-1": "pass"}})
    for invalid in (
        dict(valid, candidate_sha=CANDIDATES[1]),
        dict(valid, assignment_id="OTHER-ASSIGNMENT"),
        dict(valid, role=ENGINEERING),
        dict(valid, contract_version=2),
        dict(valid, contract_version=True),
        dict(valid, criteria_digest="0" * 64),
        dict(valid, evidence=[{"kind": "test", "ref": "https://example.invalid/raw?auth=synthetic",
                               "candidate_sha": CANDIDATES[0]}]),
        dict(valid, details={"criteria_results": {"AC-1": "pass"}, "criteria": []}),
    ):
        with pytest.raises(WorkflowError):
            store.complete(task["token"], invalid)
    store.complete(task["token"], valid)
    assert store.get(ASSIGNMENT)["criteria"] == CRITERIA
    assert state(store) == "integration_in_progress"


def test_transient_execution_failure_preserves_repair_budget_and_cancels(workflow):
    store, path = workflow
    submit(store)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    engineering_passes(store, CANDIDATES[0])
    verify_qa(store, passes=False)

    repair = claim(store, ENGINEERING)
    store.fail(repair["token"], "Synthetic worker unavailable")
    assert state(store) == "blocked"
    reopened = Store(path)
    reopened.resume(ASSIGNMENT, OPERATOR)
    retry = claim(reopened, ENGINEERING)
    assert reopened.get(ASSIGNMENT)["repair_attempts"] <= 1
    reopened.complete(retry["token"], response(retry, candidate=CANDIDATES[1]))
    assert reopened.get(ASSIGNMENT)["repair_attempts"] == 1

    reopened.cancel(ASSIGNMENT, OPERATOR, "Synthetic operator stop")
    assert state(Store(path)) == "cancelled"
    assert reopened.claim(ASSIGNMENT, "qa-worker", ACTORS[QA]) is None
    with pytest.raises(WorkflowError):
        reopened.resume(ASSIGNMENT, OPERATOR)


def test_spool_resume_path_consumes_committed_response_once(workflow, tmp_path):
    store, path = workflow
    submit(store)
    spool = SpoolExecutor(tmp_path / "spool")
    drive(store, ASSIGNMENT, spool, ACTORS)
    task_path, = list((tmp_path / "spool").rglob("*.json"))
    before = task_path.read_bytes()
    request = json.loads(before)
    operation_id = request["operation_id"]
    unrelated_spool = tmp_path / "unrelated-spool"
    with pytest.raises(WorkflowError, match="different executor"):
        drive(Store(path), ASSIGNMENT, SpoolExecutor(unrelated_spool), ACTORS)
    assert not list(unrelated_spool.rglob("request.json"))
    drive(Store(path), ASSIGNMENT, SpoolExecutor(tmp_path / "spool"), ACTORS)
    assert task_path.read_bytes() == before
    assert list((tmp_path / "spool").rglob("*.json")) == [task_path]

    reply = {
        "assignment_id": ASSIGNMENT, "role": PRODUCT,
        "candidate_sha": request["input"].get("candidate_sha"),
        "work_performed": "Prepared the synthetic criteria.",
        "result": "pass", "evidence": [], "next_action": "Await human approval.",
        "blockers": [], "details": {"criteria": CRITERIA},
    }
    spool.respond(operation_id, reply)
    spool.respond(operation_id, reply)
    with pytest.raises(ExecutionAmbiguous):
        spool.respond(operation_id, dict(reply, work_performed="Conflicting replacement."))
    for _ in range(2):
        drive(Store(path), ASSIGNMENT, SpoolExecutor(tmp_path / "spool"), ACTORS)
    assert Store(path).get(ASSIGNMENT)["criteria"] == CRITERIA
    assert state(Store(path)) == "awaiting_requirements_approval"


def test_missing_execution_configuration_blocks_without_invoking_agent(workflow, tmp_path):
    store, _ = workflow
    submit(store)
    drive(store, ASSIGNMENT, CommandExecutor(tmp_path / "spool", {}), ACTORS)
    assert state(store) == "blocked"
    assert store.get(ASSIGNMENT)["repair_attempts"] == 0


def finish_integration(store, candidate):
    task = claim(store, INTEGRATION)
    evidence = {
        "kind": "ci", "ref": "https://example.invalid/checks/synthetic-exact-head",
        "candidate_sha": candidate, "result": "pass",
    }
    outcome = response(task, evidence=[evidence])
    with pytest.raises(WorkflowError):
        store.complete(task["token"], outcome)
    with pytest.raises(WorkflowError):
        store.complete(task["token"], outcome, verified_ci=dict(evidence, candidate_sha=BASE))
    artifact = {
        "kind": "mct-test-results", "ref": "https://example.invalid/actions/artifacts/7",
        "candidate_sha": candidate, "result": "pass", "sha256": "a" * 64,
    }
    store.complete(task["token"], outcome, verified_ci=dict(evidence, artifact_evidence=[artifact]))
    assert store.get(ASSIGNMENT)["integration_evidence"]["ci"]["artifact_evidence"] == [artifact]


def test_exact_release_approval_invalidates_on_revision_change(workflow):
    store, _ = workflow
    submit(store)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    engineering_passes(store, CANDIDATES[0])
    verify_qa(store)
    finish_integration(store, CANDIDATES[0])
    release = claim(store, RELEASE)
    store.complete(release["token"], response(release))
    assert state(store) == "awaiting_release_approval"
    assert store.get(ASSIGNMENT)["release_evidence"]["integration"]["ci"]["artifact_evidence"][0]["sha256"] == "a" * 64

    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "release", ACTORS[RELEASE], candidate_sha=CANDIDATES[0])
    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "release", OPERATOR, candidate_sha=CANDIDATES[1])
    store.approve(ASSIGNMENT, "release", OPERATOR, candidate_sha=CANDIDATES[0])
    store.replace_candidate(ASSIGNMENT, OPERATOR, CANDIDATES[1], "Synthetic candidate changed")
    with pytest.raises(WorkflowError):
        store.mark_released(ASSIGNMENT, OPERATOR, candidate_sha=CANDIDATES[0])
    verify_qa(store)
    finish_integration(store, CANDIDATES[1])
    release = claim(store, RELEASE)
    store.complete(release["token"], response(release))
    with pytest.raises(WorkflowError):
        store.mark_released(ASSIGNMENT, OPERATOR, candidate_sha=CANDIDATES[1])
    store.approve(ASSIGNMENT, "release", OPERATOR, candidate_sha=CANDIDATES[1])
    store.mark_released(ASSIGNMENT, OPERATOR, candidate_sha=CANDIDATES[1])
    assert state(store) == "released"


def test_staging_gate_is_distinct_from_passing_ci(workflow):
    store, _ = workflow
    submit(store, staging_required=True)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    engineering_passes(store, CANDIDATES[0])
    verify_qa(store)
    finish_integration(store, CANDIDATES[0])
    assert state(store) == "awaiting_staging"
    assert store.claim(ASSIGNMENT, "qa-worker", ACTORS[RELEASE]) is None
    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "release", OPERATOR, candidate_sha=CANDIDATES[0])
    with pytest.raises(WorkflowError):
        store.record_staging(ASSIGNMENT, OPERATOR, {
            "kind": "staging", "ref": "https://example.invalid/staging",
            "candidate_sha": BASE, "result": "pass",
        })
    store.record_staging(ASSIGNMENT, OPERATOR, {
        "kind": "staging", "ref": "https://example.invalid/staging",
        "candidate_sha": CANDIDATES[0], "result": "pass",
    })
    claim(store, RELEASE)


def test_ambiguous_worker_failure_requires_reconciliation_and_keeps_operation(workflow):
    store, _ = workflow
    submit(store)
    task = claim(store, PRODUCT)
    store.fail(task["token"], "Synthetic connection lost after submitting work", ambiguous=True)
    assert state(store) == "blocked"
    with pytest.raises(WorkflowError):
        store.resume(ASSIGNMENT, OPERATOR)
    assert store.claim(ASSIGNMENT, "qa-worker", ACTORS[PRODUCT]) is None
    store.resume(ASSIGNMENT, OPERATOR, reconciled=True)
    same = claim(store, PRODUCT)
    assert same["operation_id"] == task["operation_id"]
    store.complete(same["token"], response(same, details={"criteria": CRITERIA}))
    assert state(store) == "awaiting_requirements_approval"


def test_trusted_command_runs_in_scrubbed_context_and_is_not_automatically_replayed(tmp_path, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "synthetic value for environment isolation only")
    monkeypatch.setenv("HOME", str(tmp_path / "outside-worker-home"))
    script = tmp_path / "worker.py"
    script.write_text(
        "import json, os, pathlib, sys\n"
        "task = json.load(sys.stdin)\n"
        "assert 'GH_TOKEN' not in os.environ\n"
        "assert pathlib.Path(os.environ['HOME']).is_dir()\n"
        "assert pathlib.Path(os.environ['HOME']) != pathlib.Path('outside-worker-home').resolve()\n"
        "with pathlib.Path('invocations').open('a') as stream:\n"
        "    stream.write(task['operation_id'] + '\\n')\n"
        "raise SystemExit(1)\n",
        encoding="utf-8",
    )
    path = tmp_path / "workflow.sqlite3"
    store = Store(path)
    submit(store)
    settings = {PRODUCT: {"argv": [sys.executable, str(script)], "cwd": str(tmp_path), "cost_free": True}}
    spool = tmp_path / "worker-spool"
    drive(store, ASSIGNMENT, CommandExecutor(spool, settings), ACTORS)
    assert state(store) == "blocked"
    operation, = (tmp_path / "invocations").read_text().splitlines()
    assert state(Store(path)) == "blocked"
    with pytest.raises(WorkflowError):
        Store(path).resume(ASSIGNMENT, OPERATOR)

    reopened = Store(path)
    reopened.resume(ASSIGNMENT, OPERATOR, reconciled=True)
    drive(reopened, ASSIGNMENT, CommandExecutor(spool, settings), ACTORS)
    assert (tmp_path / "invocations").read_text().splitlines() == [operation]
    request = json.loads(SpoolExecutor(spool).request_path(operation).read_text())
    SpoolExecutor(spool).respond(operation, response(request, details={"criteria": CRITERIA}))
    drive(reopened, ASSIGNMENT, CommandExecutor(spool, settings), ACTORS)
    assert state(reopened) == "awaiting_requirements_approval"
    assert (tmp_path / "invocations").read_text().splitlines() == [operation]


def test_cli_persists_assignment_and_audits_authorized_operator_actions(tmp_path, capsys):
    from orchestration.__main__ import main

    config = tmp_path / "operator.json"
    config.write_text(json.dumps({"actors": ACTORS, "humans": [OPERATOR]}), encoding="utf-8")
    request = tmp_path / "request.md"
    request.write_text("Evaluate a synthetic persisted assignment.\n", encoding="utf-8")
    db = tmp_path / "orchestration.sqlite3"
    spool_path = tmp_path / "spool"
    args = ["--db", str(db), "--config", str(config)]

    def cli(*flags):
        main([*args, *flags])
        return json.loads(capsys.readouterr().out)

    cli("create", ASSIGNMENT, "--request-file", str(request), "--branch", BRANCH,
        "--issue", "2", "--pr", "1", "--base-sha", BASE)
    assignments = cli("list")
    assert any(item["assignment_id"] == ASSIGNMENT for item in assignments)
    assert cli("inspect", ASSIGNMENT)["issue"] == 2
    pending = cli("resume", ASSIGNMENT, "--spool", str(spool_path))
    op = pending["pending_operation"]
    spool = SpoolExecutor(spool_path)
    task = json.loads(spool.request_path(op).read_text())
    output_file = tmp_path / "role-output.json"
    output_file.write_text(json.dumps(response(task, details={"criteria": CRITERIA})), encoding="utf-8")
    cli("respond", op, "--spool", str(spool_path), "--output-file", str(output_file))
    cli("resume", ASSIGNMENT, "--spool", str(spool_path))
    assert cli("inspect", ASSIGNMENT)["state"] == "awaiting_requirements_approval"
    with pytest.raises(SystemExit) as denied:
        cli("approve", ASSIGNMENT, "requirements", "--human", ACTORS[PRODUCT], "--reason", "Attempt.")
    assert denied.value.code == 2
    assert "does not authorize" in capsys.readouterr().err
    cli("approve", ASSIGNMENT, "requirements", "--human", OPERATOR, "--reason", "Approved fixture.")
    assert cli("inspect", ASSIGNMENT)["state"] == "approved"

    handoffs = cli("handoffs", ASSIGNMENT)
    assert handoffs["records"]
    assert cli("defects", ASSIGNMENT)["records"] == []
    assert cli("repairs", ASSIGNMENT)["records"] == []
    assert cli("release-evidence", ASSIGNMENT)["records"] == []
    cli("cancel", ASSIGNMENT, "--human", OPERATOR, "--reason", "Stopped fixture.")
    assert cli("inspect", ASSIGNMENT)["state"] == "cancelled"


def test_poker_database_is_refused_without_modification(tmp_path):
    poker_data = tmp_path / "synthetic-handlogger.sqlite3"
    with sqlite3.connect(poker_data) as connection:
        connection.execute("CREATE TABLE hands (id TEXT PRIMARY KEY)")
        connection.execute("INSERT INTO hands VALUES ('synthetic-hand-id')")
    before = poker_data.read_bytes()
    with pytest.raises(WorkflowError):
        Store(poker_data)
    assert poker_data.read_bytes() == before


def test_reclaimed_role_does_not_erase_previous_actor_separation(tmp_path):
    now = [1700000000]
    store = Store(tmp_path / "orchestration.sqlite3", clock=lambda: now[0])
    submit(store)
    original = claim(store, PRODUCT, lease_seconds=5)
    now[0] += 10
    replacement = claim(store, PRODUCT, actor="replacement-product", worker="replacement-worker")
    assert original["operation_id"] == replacement["operation_id"]
    store.complete(replacement["token"], response(replacement, details={"criteria": CRITERIA}))

    with pytest.raises(WorkflowError):
        store.approve(ASSIGNMENT, "requirements", ACTORS[PRODUCT])
    store.approve(ASSIGNMENT, "requirements", OPERATOR)

    original = claim(store, ENGINEERING, lease_seconds=5)
    now[0] += 10
    replacement = claim(store, ENGINEERING, actor="replacement-engineer", worker="replacement-worker")
    assert original["operation_id"] == replacement["operation_id"]
    store.complete(replacement["token"], response(replacement, candidate=CANDIDATES[0]))
    with pytest.raises(WorkflowError):
        store.claim(ASSIGNMENT, "verification-worker", ACTORS[ENGINEERING])
    verify_qa(store)


def test_concurrent_drivers_reconcile_identical_ci_handoff(workflow, tmp_path):
    store, path = workflow
    submit(store)
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    candidate = CANDIDATES[0]
    engineering_passes(store, candidate)
    verify_qa(store)

    spool_dir = tmp_path / "spool"
    spool = SpoolExecutor(spool_dir)
    operation = drive(store, ASSIGNMENT, spool, ACTORS)["pending_operation"]
    task = claim(store, INTEGRATION, worker="operator-runner")
    spool.respond(operation, response(task))
    both_verifying = Barrier(2, timeout=10)

    def run(observation):
        def verify(current):
            assert current["candidate_sha"] == candidate
            both_verifying.wait()
            return {
                "kind": "ci", "ref": "https://example.invalid/checks/synthetic-exact-head",
                "candidate_sha": candidate, "result": "pass", "observed_at": observation,
            }
        return drive(Store(path), ASSIGNMENT, SpoolExecutor(spool_dir), ACTORS, verify_ci=verify)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, ("2026-12-01T12:00:00Z", "2026-12-01T12:00:01Z")))
    assert all(item["assignment"]["state"] == "awaiting_release_approval" for item in results)
    completions = [record for record in store.history(ASSIGNMENT) if record["event"] == "handoff_completed"]
    assert sum(record["data"]["output"]["role"] == INTEGRATION for record in completions) == 1


def test_requirements_revision_fences_prior_approval(workflow):
    store, _ = workflow
    submit(store, required_gates=("scope_change",))
    finish_requirements(store)
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    old_digest = store.get(ASSIGNMENT)["criteria_digest"]
    store.revise_requirements(ASSIGNMENT, OPERATOR, "Verify the revised synthetic constraint.", "Scope changed.")
    finish_requirements(store)
    state_after_revision = store.get(ASSIGNMENT)
    assert state_after_revision["criteria_digest"] != old_digest
    assert state_after_revision["approvals"][0]["valid"] is False
    store.approve(ASSIGNMENT, "scope_change", OPERATOR)
    assert store.claim(ASSIGNMENT, "qa-worker", ACTORS[ENGINEERING]) is None
    store.approve(ASSIGNMENT, "requirements", OPERATOR)
    assert state(store) == "approved"
