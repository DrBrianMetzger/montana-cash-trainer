"""Independent recovery acceptance checks using synthetic operator state."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import sqlite3
import subprocess
import sys
from zipfile import ZipFile

import pytest

from orchestration.contracts import ROLES
from orchestration.core import Store
from orchestration.execution import SpoolExecutor, drive


ASSIGNMENT = "MCT-006B-QA"
OWNER = "checkpoint-fixture-owner"
ACTORS = {role: f"checkpoint-fixture-{role}" for role in ROLES}
CRITERIA = [{"id": "AC-1", "description": "Continue the approved synthetic workflow."}]


def _cli(db, config, *args, failure=None):
    command = [sys.executable, "-m", "orchestration", "--config", str(config)]
    if db is not None:
        command.extend(("--db", str(db)))
    result = subprocess.run(
        [*command, *(str(arg) for arg in args)],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if failure is not None:
        assert result.returncode == 2, result
        assert failure.casefold() in result.stderr.casefold(), result.stderr
        return None
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def _product_response():
    return {
        "contract_version": 1,
        "assignment_id": ASSIGNMENT,
        "role": "product_architect",
        "candidate_sha": None,
        "criteria_digest": None,
        "work_performed": "Reviewed the synthetic request and proposed an acceptance criterion.",
        "evidence": [],
        "result": "pass",
        "next_action": "Present the synthetic criterion for operator approval.",
        "blockers": [],
        "details": {"criteria": CRITERIA},
    }


@pytest.fixture
def source(tmp_path):
    home = tmp_path / "origin"
    home.mkdir(mode=0o700)
    config = _write_json(home / "operator.json", {"actors": ACTORS, "humans": [OWNER]})
    request = home / "request.md"
    request.write_text("Exercise a checkpoint using synthetic records.", encoding="utf-8")
    db, spool = home / "workflow.sqlite3", home / "spool"
    _cli(db, config, "create", ASSIGNMENT, "--request-file", request,
         "--branch", "feature/checkpoint-fixture")
    return db, spool, config


@pytest.fixture
def approval_gate(source):
    db, spool, config = source
    pending = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)
    operation_id = pending["pending_operation"]
    output = _write_json(config.parent / "product-output.json", _product_response())
    _cli(db, config, "respond", operation_id, "--spool", spool, "--output-file", output)
    gate = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)["assignment"]
    assert gate["state"] == "awaiting_requirements_approval"
    assert gate["criteria"] == CRITERIA
    return db, spool, config


def _export(db, config, spool, checkpoint):
    _cli(db, config, "checkpoint-export", "--spool", spool, "--checkpoint", checkpoint)
    assert checkpoint.is_file()
    return checkpoint


def _restore(config, checkpoint, workspace, *, human=OWNER, failure=None):
    return _cli(None, config, "checkpoint-import", checkpoint,
                "--workspace", workspace, "--human", human,
                "--reason", "Restore a verified synthetic checkpoint.", failure=failure)


def _approve(db, config, *, human=OWNER, failure=None):
    return _cli(db, config, "approve", ASSIGNMENT, "requirements", "--human", human,
                "--reason", "Approve the synthetic acceptance criterion.", failure=failure)


def test_checkpoint_restores_approval_gate_and_resumes_in_a_different_directory(approval_gate, tmp_path):
    db, spool, config = approval_gate
    state_before = Store(db).get(ASSIGNMENT)
    audit_before = Store(db).history(ASSIGNMENT)
    checkpoint = _export(db, config, spool, tmp_path / "gate.checkpoint")
    workspace = tmp_path / "isolated-recovery"
    restored_db = workspace / "workflow.sqlite"

    inspection = _cli(None, config, "checkpoint-inspect", checkpoint)
    validation = _cli(None, config, "checkpoint-validate", checkpoint)
    assert inspection["format_version"] == 1
    assert inspection["assignments"][ASSIGNMENT]["audit_sequence"] == state_before["version"]
    assert "workflow.sqlite" in inspection["files"]
    assert config.name not in inspection["files"]
    assert validation
    assert not workspace.exists()
    _restore(config, checkpoint, workspace, human=ACTORS["product_architect"], failure="human")
    assert not workspace.exists()
    _restore(config, checkpoint, workspace)
    assert (workspace / "spool" / ".spool-id").read_text().strip() == inspection["spool_id"]

    restored = Store(restored_db)
    state_after = restored.get(ASSIGNMENT)
    for field in ("criteria", "criteria_digest", "approvals", "requirements_revision", "state"):
        assert state_after[field] == state_before[field]
    audit_after = restored.history(ASSIGNMENT)
    assert audit_after[:len(audit_before)] == audit_before
    assert [entry["event"] for entry in audit_after[len(audit_before):]] == ["spool_reattached"]
    assert audit_after[-1]["actor"] == OWNER
    assert not (workspace / config.name).exists()
    assert not (workspace / "request.md").exists()

    _restore(config, checkpoint, workspace)
    assert restored.history(ASSIGNMENT) == audit_after
    _approve(restored_db, config, human=ACTORS["product_architect"], failure="authorize")
    assert restored.history(ASSIGNMENT) == audit_after
    _approve(restored_db, config)
    next_step = _cli(restored_db, config, "resume", ASSIGNMENT, "--spool", workspace / "spool")
    next_request = json.loads(
        (workspace / "spool" / next_step["pending_operation"] / "request.json").read_text()
    )
    assert next_request["role"] == "software_engineer"
    assert next_request["input"]["assignment_id"] == ASSIGNMENT
    assert next_request["input"]["criteria_digest"] == state_before["criteria_digest"]
    assert Store(db).history(ASSIGNMENT) == audit_before


def test_checkpoint_rejects_divergent_and_stale_imports_without_changing_history(approval_gate, tmp_path):
    db, spool, config = approval_gate
    checkpoint = _export(db, config, spool, tmp_path / "common.checkpoint")
    target = tmp_path / "active-recovery"
    _restore(config, checkpoint, target)

    restored_db = target / "workflow.sqlite"
    _approve(restored_db, config)
    active = Store(restored_db)
    active_history = active.history(ASSIGNMENT)
    _restore(config, checkpoint, target, failure="")
    assert active.history(ASSIGNMENT) == active_history

    source = Store(db)
    source.revise_requirements(ASSIGNMENT, OWNER, "An alternative synthetic request.", "Fork the fixture.")
    assert source.history(ASSIGNMENT) != active_history
    divergent = _export(db, config, spool, tmp_path / "different.checkpoint")
    _restore(config, divergent, target, failure="")
    assert active.history(ASSIGNMENT) == active_history


def test_checkpoint_reconciles_interrupted_command_without_duplicate_dispatch(source, tmp_path):
    db, spool, config = source
    invocations = tmp_path / "invocations"
    script = tmp_path / "synthetic-worker.py"
    script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "operation = json.load(sys.stdin)['operation_id']\n"
        "with Path(sys.argv[1]).open('a', encoding='utf-8') as log:\n"
        "    log.write(operation + '\\n')\n"
        "raise SystemExit(1)\n",
        encoding="utf-8",
    )
    configuration = json.loads(config.read_text())
    configuration["commands"] = {
        "product_architect": {"argv": [sys.executable, str(script), str(invocations)],
                              "cwd": str(tmp_path), "cost_free": True}
    }
    _write_json(config, configuration)
    with ThreadPoolExecutor(max_workers=2) as workers:
        flags = ("resume", ASSIGNMENT, "--spool", spool, "--executor", "command")
        attempts = [workers.submit(_cli, db, config, *flags) for _ in range(2)]
        for attempt in attempts:
            interrupted = attempt.result()["assignment"]
            assert interrupted["state"] == "blocked"
            assert interrupted["blocker"]["ambiguous"] is True
    operation, = invocations.read_text().splitlines()

    checkpoint = _export(db, config, spool, tmp_path / "interrupted.checkpoint")
    workspace = tmp_path / "interrupted-recovery"
    _restore(config, checkpoint, workspace)
    restored_db, restored_spool = workspace / "workflow.sqlite", workspace / "spool"
    marker = restored_spool / operation / "started"
    reservation = marker.read_bytes()
    unblock = ("unblock", ASSIGNMENT, "--human", OWNER, "--reason", "Reconciled the synthetic worker.")
    _cli(restored_db, config, *unblock, failure="reconcile")
    _cli(restored_db, config, *unblock, "--reconciled")
    marker.unlink()
    _cli(restored_db, config, "resume", ASSIGNMENT, "--spool", restored_spool,
         "--executor", "command", failure="missing")
    assert invocations.read_text().splitlines() == [operation]
    marker.write_bytes(reservation)
    output = _write_json(config.parent / "product-output.json", _product_response())
    _cli(restored_db, config, "respond", operation, "--spool", restored_spool, "--output-file", output)
    for _ in range(2):
        resumed = _cli(restored_db, config, "resume", ASSIGNMENT, "--spool", restored_spool,
                       "--executor", "command")
        assert resumed["assignment"]["state"] == "awaiting_requirements_approval"
    assert invocations.read_text().splitlines() == [operation]
    events = Store(restored_db).history(ASSIGNMENT)
    handoffs = [entry for entry in events if entry["event"] == "handoff_completed"]
    assert [entry["data"]["operation_id"] for entry in handoffs] == [operation]


@pytest.mark.parametrize("damage", ["checksum", "missing", "mismatched_assignment", "unexpected_path"])
def test_checkpoint_validation_and_import_reject_corrupted_archives(approval_gate, tmp_path, damage):
    db, spool, config = approval_gate
    checkpoint = _export(db, config, spool, tmp_path / "intact.checkpoint")
    with ZipFile(checkpoint) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    response = next(name for name in entries if name.endswith("/response.json"))
    if damage == "checksum":
        entries[response] += b" "
    elif damage == "missing":
        del entries[response]
    elif damage == "mismatched_assignment":
        body = json.loads(entries[response])
        body["assignment_id"] = "unrelated-synthetic-assignment"
        entries[response] = json.dumps(body).encode()
        manifest = json.loads(entries["manifest.json"])
        manifest["files"][response] = {
            "sha256": sha256(entries[response]).hexdigest(), "bytes": len(entries[response]),
        }
        entries["manifest.json"] = json.dumps(manifest).encode()
    else:
        entries["../escaped.json"] = b"{}"

    damaged = tmp_path / "damaged.checkpoint"
    with ZipFile(damaged, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    _cli(db, config, "checkpoint-validate", damaged, failure="")
    target = tmp_path / "corrupted-recovery"
    _restore(config, damaged, target, failure="")
    assert not target.exists()
    assert not (tmp_path / "escaped.json").exists()


def test_concurrent_identical_imports_publish_one_reattachment(approval_gate, tmp_path):
    db, spool, config = approval_gate
    checkpoint = _export(db, config, spool, tmp_path / "concurrent.checkpoint")
    target = tmp_path / "concurrent-recovery"

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(_restore, config, checkpoint, target) for _ in range(2)]
        for attempt in attempts:
            attempt.result()

    history = Store(target / "workflow.sqlite").history(ASSIGNMENT)
    assert [entry["event"] for entry in history].count("spool_reattached") == 1
    assert [entry["event"] for entry in history].count("handoff_completed") == 1


@pytest.mark.parametrize("member", ["request.json", "response.json"])
def test_export_rejects_missing_bound_handoff_records(approval_gate, tmp_path, member):
    db, spool, config = approval_gate
    record, = spool.glob(f"*/{member}")
    record.unlink()
    checkpoint = tmp_path / "incomplete.checkpoint"
    _cli(db, config, "checkpoint-export", "--spool", spool, "--checkpoint", checkpoint, failure="")
    assert not checkpoint.exists()


def test_relocated_active_spool_requires_authorized_reattachment(source, tmp_path):
    db, spool, config = source
    leased = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)
    operation_id = leased["pending_operation"]
    checkpoint = _export(db, config, spool, tmp_path / "relocate.checkpoint")
    history = Store(db).history(ASSIGNMENT)
    relocated = spool.rename(tmp_path / "relocated-spool")
    _cli(db, config, "resume", ASSIGNMENT, "--spool", relocated, failure="")
    assert Store(db).history(ASSIGNMENT) == history

    def reattach(human, *, failure=None):
        return _cli(db, config, "checkpoint-reattach", checkpoint, "--spool", relocated,
                    "--human", human, "--reason", "Move the synthetic active spool.", failure=failure)

    with (relocated / operation_id / "request.json").open("a") as record:
        record.write(" ")
    reattach(OWNER, failure="")
    assert Store(db).history(ASSIGNMENT) == history
    request_path = relocated / operation_id / "request.json"
    request_path.write_bytes(request_path.read_bytes()[:-1])
    reattach(ACTORS["product_architect"], failure="human")
    assert Store(db).history(ASSIGNMENT) == history
    reattach(OWNER)
    _cli(db, config, "resume", ASSIGNMENT, "--spool", spool, failure="")
    resumed = _cli(db, config, "resume", ASSIGNMENT, "--spool", relocated)
    assert resumed["pending_operation"] == operation_id
    after = Store(db).history(ASSIGNMENT)
    assert after[:len(history)] == history
    assert [entry["event"] for entry in after[len(history):]] == ["spool_reattached", "operation_reclaimed"]
    assert after[-1]["data"]["operation_id"] == operation_id


def test_concurrent_stage_change_cannot_dispatch_next_role_as_previous_actor(approval_gate, monkeypatch):
    db, spool, config = approval_gate
    _approve(db, config)
    store, concurrent_store = Store(db), Store(db)
    pending_role = store.pending_role

    def advance_after_role_read(assignment):
        role = pending_role(assignment)
        if role == "software_engineer":
            task = concurrent_store.claim(assignment, "concurrent-synthetic-runner", ACTORS[role])
            output = {
                "assignment_id": assignment,
                "role": role,
                "candidate_sha": "a" * 40,
                "criteria_digest": task["input"]["criteria_digest"],
                "work_performed": "Implemented the synthetic candidate.",
                "evidence": [],
                "result": "pass",
                "next_action": "Present the synthetic candidate for QA.",
                "blockers": [],
            }
            concurrent_store.complete(task["token"], output)
        return role

    monkeypatch.setattr(store, "pending_role", advance_after_role_read)
    drive(store, ASSIGNMENT, SpoolExecutor(spool), ACTORS)
    if store.pending_role(ASSIGNMENT) == "qa_engineer":
        drive(store, ASSIGNMENT, SpoolExecutor(spool), ACTORS)
    qa_claims = [
        event for event in store.history(ASSIGNMENT)
        if event["event"] == "operation_claimed" and event["data"]["role"] == "qa_engineer"
    ]
    assert [record["actor"] for record in qa_claims] == [ACTORS["qa_engineer"]]


def test_checkpoint_preserves_revised_approvals_repairs_and_evidence(approval_gate, tmp_path):
    db, spool, config = approval_gate
    revised_request = config.parent / "revised-request.md"
    revised_request.write_text("Continue after a deliberately revised fixture request.", encoding="utf-8")
    _cli(db, config, "revise-requirements", ASSIGNMENT, "--human", OWNER,
         "--reason", "Exercise revision history.", "--request-file", revised_request)
    pending = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)

    def reply(**changes):
        operation = pending["pending_operation"]
        request = json.loads((spool / operation / "request.json").read_text())
        fields = _product_response()
        fields.update(role=request["role"], candidate_sha=request["input"]["candidate_sha"],
                      criteria_digest=request["input"].get("criteria_digest"), details={})
        fields.update(changes)
        output = _write_json(config.parent / "handoff.json", fields)
        _cli(db, config, "respond", operation, "--spool", spool, "--output-file", output)
        return _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)

    reply(details={"criteria": CRITERIA})
    approved = _approve(db, config)
    assert approved["requirements_revision"] == 2
    assert approved["approvals"][0]["criteria_digest"] == approved["criteria_digest"]
    pending = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)
    pending = reply(candidate_sha="a" * 40)
    evidence = [{"kind": "test", "ref": "artifacts/synthetic-repair-result.json",
                 "candidate_sha": "a" * 40}]
    defect = {"criterion_id": "AC-1", "expected": "One synthetic handoff.",
              "actual": "Two synthetic handoffs.", "reproduce": "Run the synthetic fixture."}
    pending = reply(result="fail", evidence=evidence,
                    details={"criteria_results": {"AC-1": "fail"}, "defects": [defect]})
    pending = reply(candidate_sha="b" * 40)
    assert pending["assignment"]["repair_attempts"] == 1

    checkpoint = _export(db, config, spool, tmp_path / "repair.checkpoint")
    target = tmp_path / "repair-recovery"
    _restore(config, checkpoint, target)
    restored_db = target / "workflow.sqlite"
    restored = Store(restored_db).get(ASSIGNMENT)
    assert restored["requirements_revision"] == 2
    assert restored["approvals"] == approved["approvals"]
    assert restored["candidate_sha"] == "b" * 40
    assert restored["operation_id"] == pending["pending_operation"]
    defects = _cli(restored_db, config, "defects", ASSIGNMENT)["records"]
    assert defects == [{"candidate_sha": "a" * 40, **defect}]
    repairs = _cli(restored_db, config, "repairs", ASSIGNMENT)["records"]
    assert [record["data"]["output"]["candidate_sha"] for record in repairs] == ["b" * 40]
    handoffs = _cli(restored_db, config, "handoffs", ASSIGNMENT)["records"]
    assert any(event["data"]["output"]["evidence"] == evidence for event in handoffs)


def test_checkpoint_does_not_reactivate_an_invalidated_approval(source, tmp_path):
    db, spool, config = source
    operation = _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)["pending_operation"]
    proposal = _product_response()
    proposal["details"]["required_gates"] = ["scope_change"]
    output = _write_json(config.parent / "gated-requirements.json", proposal)
    _cli(db, config, "respond", operation, "--spool", spool, "--output-file", output)
    _cli(db, config, "resume", ASSIGNMENT, "--spool", spool)
    _approve(db, config)
    store = Store(db)
    store.revise_requirements(ASSIGNMENT, OWNER, "Review the amended synthetic request.", "Revise fixture.")
    assert store.get(ASSIGNMENT)["approvals"][0]["valid"] is False

    checkpoint = _export(db, config, spool, tmp_path / "invalidated-approval.checkpoint")
    with ZipFile(checkpoint) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    modified_db = tmp_path / "edited-fixture.sqlite"
    modified_db.write_bytes(entries["workflow.sqlite"])
    with closing(sqlite3.connect(modified_db)) as connection, connection:
        item = json.loads(connection.execute("SELECT body FROM assignments").fetchone()[0])
        item["approvals"][0]["valid"] = True
        connection.execute("UPDATE assignments SET body=?", (json.dumps(item),))
        edited_state = {
            "assignments": connection.execute("SELECT * FROM assignments ORDER BY assignment_id").fetchall(),
            "operations": connection.execute("SELECT * FROM operations ORDER BY operation_id").fetchall(),
            "audit": connection.execute("SELECT * FROM audit_events ORDER BY assignment_id, version").fetchall(),
        }

    manifest = json.loads(entries["manifest.json"])
    entries["workflow.sqlite"] = modified_db.read_bytes()
    manifest["files"]["workflow.sqlite"] = {
        "bytes": len(entries["workflow.sqlite"]), "sha256": sha256(entries["workflow.sqlite"]).hexdigest(),
    }
    manifest["database_sha256"] = sha256(
        json.dumps(edited_state, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    entries["manifest.json"] = json.dumps(manifest).encode()
    modified = tmp_path / "reactivated-approval.checkpoint"
    with ZipFile(modified, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    _cli(None, config, "checkpoint-validate", modified, failure="approval")


def test_checkpoint_includes_committed_sqlite_wal_without_copying_sidecars(approval_gate, tmp_path):
    db, spool, config = approval_gate
    with closing(sqlite3.connect(db)) as keeper:
        assert keeper.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        keeper.execute("BEGIN")
        assert keeper.execute("SELECT count(*) FROM assignments").fetchone() == (1,)
        Store(db).revise_requirements(
            ASSIGNMENT, OWNER, "This committed revision begins in the WAL.", "Test WAL backup.",
        )
        wal = db.with_name(db.name + "-wal")
        assert wal.stat().st_size > 0
        checkpoint = _export(db, config, spool, tmp_path / "wal.checkpoint")
        with ZipFile(checkpoint) as archive:
            assert all(not name.endswith(("-wal", "-shm")) for name in archive.namelist())

    target = tmp_path / "wal-recovery"
    _restore(config, checkpoint, target)
    item = Store(target / "workflow.sqlite").get(ASSIGNMENT)
    assert item["requirements_revision"] == 2
    assert item["request"] == "This committed revision begins in the WAL."
