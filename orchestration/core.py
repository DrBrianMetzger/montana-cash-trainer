"""SQLite-backed workflow with operator gates, fenced leases and durable handoffs."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
import sqlite3
from time import time
from uuid import uuid4

from .contracts import (
    CONTRACT_VERSION, OPTIONAL_GATES, ROLES, WorkflowError, evidence_item, revision,
    text, validate_output,
)

SCHEMA_VERSION = 1
REPAIR_LIMIT = 3
TERMINAL = {'released', 'cancelled'}
TASK_STAGE = {
    'submitted': ('product_architect', 'requirements_in_progress'),
    'requirements_in_progress': ('product_architect', 'requirements_in_progress'),
    'approved': ('software_engineer', 'development_in_progress'),
    'development_in_progress': ('software_engineer', 'development_in_progress'),
    'qa_in_progress': ('qa_engineer', 'qa_in_progress'),
    'qa_failed': ('software_engineer', 'repair_in_progress'),
    'repair_in_progress': ('software_engineer', 'repair_in_progress'),
    'integration_in_progress': ('integration_engineer', 'integration_in_progress'),
    'awaiting_release_approval': ('release_manager', 'awaiting_release_approval'),
}
SCHEMA = """
CREATE TABLE assignments (
    assignment_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL,
    body TEXT NOT NULL
);
CREATE TABLE operations (
    operation_id TEXT PRIMARY KEY,
    assignment_id TEXT NOT NULL REFERENCES assignments(assignment_id),
    stage TEXT NOT NULL,
    role TEXT NOT NULL,
    actor TEXT NOT NULL,
    worker TEXT NOT NULL,
    lease_token TEXT NOT NULL UNIQUE,
    lease_expires_at REAL NOT NULL,
    outcome TEXT NOT NULL,
    delivery_uncertain INTEGER NOT NULL DEFAULT 0,
    receipt TEXT
);
CREATE INDEX operations_assignment ON operations(assignment_id);
CREATE TABLE audit_events (
    assignment_id TEXT NOT NULL REFERENCES assignments(assignment_id),
    version INTEGER NOT NULL,
    event TEXT NOT NULL,
    actor TEXT NOT NULL,
    timestamp REAL NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (assignment_id, version)
);
"""


def _json(data):
    try:
        return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError):
        raise WorkflowError('Workflow metadata must be valid JSON') from None


def _digest(data):
    return sha256(_json(data).encode()).hexdigest()


def _ci_evidence(payload, candidate):
    if payload is None:
        return None
    ci = evidence_item(payload, candidate, required_kind='ci')
    artifacts = payload.get('artifact_evidence')
    if artifacts is not None:
        if not isinstance(artifacts, list) or len(artifacts) > 20:
            raise WorkflowError('Verified CI artifact evidence must be a list of at most 20 entries')
        ci['artifact_evidence'] = [evidence_item(artifact, candidate) for artifact in artifacts]
    return ci


def _task_stage(item):
    if item['state'] == 'awaiting_release_approval' and item['release_evidence'] is not None:
        return None
    return TASK_STAGE.get(item['state'])


def _invalidated_candidate_evidence(item):
    for approval in item['approvals']:
        if approval['gate'] == 'release':
            approval['valid'] = False
    for field in ('qa_evidence', 'integration_evidence', 'staging_evidence', 'release_evidence'):
        item[field] = None


def _operation_audit(db, assignment, operation, event):
    return [json.loads(row[0]) for row in db.execute(
        "SELECT data FROM audit_events WHERE assignment_id=? AND event=? "
        "AND json_extract(data, '$.operation_id')=? ORDER BY version",
        (assignment, event, operation),
    )]


def _attachment(db, assignment):
    row = db.execute(
        "SELECT data FROM audit_events WHERE assignment_id=? AND event='spool_reattached' "
        "ORDER BY version DESC LIMIT 1", (assignment,),
    ).fetchone()
    return json.loads(row[0]) if row else None


def _check_binding(db, item, binding, *, match_mode=True):
    assignment, operation = item['assignment_id'], item['operation_id']
    attached = _attachment(db, assignment)
    recorded = _operation_audit(db, assignment, operation, 'executor_bound')
    parts = binding.split(':')
    if attached:
        expected = [attached['to_path_sha256'], attached['spool_id']]
        if parts[1:] != expected:
            raise WorkflowError('This assignment is attached to a different executor spool')
    elif not recorded and len(parts) >= 2:
        prior = db.execute(
            "SELECT data FROM audit_events WHERE assignment_id=? AND event='executor_bound' "
            "ORDER BY version DESC LIMIT 1", (assignment,),
        ).fetchone()
        if prior:
            previous = json.loads(prior[0])['binding'].split(':')[1:]
            if previous and previous != parts[1:1 + len(previous)]:
                raise WorkflowError('This assignment is already bound to a different executor spool')
    if recorded:
        previous = recorded[0]['binding'].split(':')
        if ((match_mode and previous[0] != parts[0])
                or (not attached and previous[1:] != parts[1:len(previous)])):
            raise WorkflowError('This operation is already bound to a different executor')
        return True
    return False


def _check_spool_records(db, item, path, *, recovered_response=False):
    operation = item['operation_id']
    if operation is None:
        return
    from .execution import MAX_MESSAGE, OPERATION_ID

    if not OPERATION_ID.fullmatch(operation):
        raise WorkflowError('Invalid spool operation identity')
    assignment = item['assignment_id']
    attached = _attachment(db, assignment)
    expected = dict(attached['records'].get(operation, {})) if attached else {}
    expected.update({
        record['name']: record['sha256']
        for record in _operation_audit(db, assignment, operation, 'spool_recorded')
    })
    bound = _operation_audit(db, assignment, operation, 'executor_bound')
    if bound and bound[0]['binding'].count(':') == 1:
        expected.setdefault('request.json', None)
    slot = path / operation
    if (not recovered_response and bound and bound[0]['binding'].count(':') == 1
            and bound[0]['binding'].startswith('CommandExecutor:')
            and not any((slot / name).is_file() for name in ('started', 'response.json'))):
        raise WorkflowError('Legacy command dispatch cannot be confirmed; reconcile this operation')
    for name, digest in expected.items():
        payload = slot / name
        if (name not in {'request.json', 'response.json', 'started'}
                or slot.is_symlink() or payload.is_symlink() or not payload.is_file()
                or payload.stat().st_size > MAX_MESSAGE
                or (digest is not None and sha256(payload.read_bytes()).hexdigest() != digest)):
            raise WorkflowError('A journaled spool record is missing or corrupt; reconcile the operation')


class Store:
    """Single operator-owned SQLite store. The OS account controls access to its path."""

    def __init__(self, path, clock=None, *, operators=None):
        self.path = Path(path).resolve()
        self.clock = clock or time
        self.operators = None if operators is None else {
            text(name, 'Operator identity', limit=100) for name in operators
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
        with self._transaction() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            )}
            if version == 0 and not tables:
                for statement in SCHEMA.split(';'):
                    if statement.strip():
                        db.execute(statement)
                db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
            elif version != SCHEMA_VERSION or tables != {'assignments', 'operations', 'audit_events'}:
                raise WorkflowError('Database is not a supported MCT orchestration store')

    @contextmanager
    def _transaction(self, *, write=True):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys = ON')
            with db:
                db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield db

    @staticmethod
    def _item(db, assignment_id):
        row = db.execute(
            'SELECT body FROM assignments WHERE assignment_id = ?', (assignment_id,)
        ).fetchone()
        if not row:
            raise WorkflowError('Assignment does not exist')
        return json.loads(row['body'])

    def _actor(self, db, human):
        value = text(human, 'Human operator', limit=100)
        if value.casefold() in ROLES or (self.operators is not None and value not in self.operators):
            raise WorkflowError('This action requires an authorized human operator')
        if db.execute(
            "SELECT 1 FROM audit_events WHERE event IN ('operation_claimed', 'operation_reclaimed') "
            'AND lower(actor) = lower(?)', (value,)
        ).fetchone():
            raise WorkflowError('An agent identity cannot perform a human approval or operator action')
        return value

    def _event(self, db, item, event, actor, data, *, creating=False):
        previous = item['version']
        item.update(version=previous + 1, updated_at=self.clock())
        if creating:
            db.execute(
                'INSERT INTO assignments VALUES (?, ?, ?)',
                (item['assignment_id'], item['version'], _json(item)),
            )
        else:
            saved = db.execute(
                'UPDATE assignments SET version=?, body=? WHERE assignment_id=? AND version=?',
                (item['version'], _json(item), item['assignment_id'], previous),
            )
            if saved.rowcount != 1:
                raise WorkflowError('Assignment version changed. Reload before retrying.')
        db.execute(
            'INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?)',
            (item['assignment_id'], item['version'], event, actor, item['updated_at'], _json(data)),
        )
        return item

    def submit(self, assignment_id, request, branch, issue=None, pr=None, base_sha=None,
               required_gates=(), staging_required=False):
        key = text(assignment_id, 'Assignment ID', limit=100)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', key):
            raise WorkflowError('Assignment ID must use letters, numbers, periods, underscores or hyphens')
        branch = text(branch, 'Feature branch', limit=200)
        if (branch.casefold().removeprefix('refs/heads/') in {'main', 'master'}
                or branch.startswith(('-', '/')) or not re.fullmatch(r'[A-Za-z0-9_./-]+', branch)
                or any(piece in ('', '.', '..') for piece in branch.split('/')) or '..' in branch):
            raise WorkflowError('An authorized non-production feature branch is required')
        if type(staging_required) is not bool:
            raise WorkflowError('The staging requirement must be true or false')
        gates = list(required_gates)
        if any(gate not in OPTIONAL_GATES for gate in gates):
            raise WorkflowError('Invalid human approval gate')
        link_values = {}
        for field, value in (('issue', issue), ('pr', pr)):
            if type(value) is int and value > 0:
                link_values[field] = value
            elif value is not None:
                link_values[field] = text(value, field, limit=250)
            else:
                link_values[field] = None
        request = text(request, 'Feature request')
        base_sha = revision(base_sha, optional=True)
        new_item = {
            'assignment_id': key, 'request': request, 'branch': branch, **link_values,
            'base_sha': base_sha, 'candidate_sha': None, 'state': 'submitted',
            'version': 0, 'schema_version': SCHEMA_VERSION, 'created_at': self.clock(),
            'criteria': [], 'criteria_digest': None, 'requirements_revision': 1,
            'required_gates': sorted(set(gates)),
            'approvals': [], 'staging_required': staging_required, 'repair_attempts': 0,
            'defects': [], 'blocker': None, 'assigned_agent': None, 'operation_id': None,
            'qa_evidence': None, 'integration_evidence': None, 'staging_evidence': None,
            'release_evidence': None, 'release_status': 'pending',
        }
        with self._transaction() as db:
            if db.execute('SELECT 1 FROM assignments WHERE assignment_id=?', (key,)).fetchone():
                existing = self._item(db, key)
                immutable_fields = ('request', 'branch', 'issue', 'pr', 'base_sha', 'staging_required')
                record = db.execute(
                    'SELECT data FROM audit_events WHERE assignment_id=? AND version=1', (key,)
                ).fetchone()
                original = json.loads(record[0])
                if any(original[field] != new_item[field] for field in (*immutable_fields, 'required_gates')):
                    raise WorkflowError('Assignment ID already belongs to a different request')
                return existing
            return self._event(
                db, new_item, 'submitted', 'operator',
                {field: new_item[field] for field in (
                    'request', 'branch', 'base_sha', 'issue', 'pr', 'required_gates', 'staging_required',
                )},
                creating=True,
            )

    def get(self, assignment_id):
        with self._transaction(write=False) as db:
            return self._item(db, assignment_id)

    def list(self):
        with self._transaction(write=False) as db:
            return [json.loads(row[0]) for row in db.execute(
                'SELECT body FROM assignments ORDER BY assignment_id'
            )]

    def history(self, assignment_id):
        with self._transaction(write=False) as db:
            self._item(db, assignment_id)
            return [{**dict(row), 'data': json.loads(row['data'])} for row in db.execute(
                'SELECT version, event, actor, timestamp, data FROM audit_events '
                'WHERE assignment_id=? ORDER BY version', (assignment_id,)
            )]

    def pending_role(self, assignment_id):
        stage = _task_stage(self.get(assignment_id))
        return stage[0] if stage else None

    @staticmethod
    def _role_input(item, role):
        values = {
            'contract_version': CONTRACT_VERSION,
            'assignment_id': item['assignment_id'],
            'role': role,
            'candidate_sha': item['candidate_sha'],
        }
        fields = {
            'product_architect': ('request', 'required_gates', 'requirements_revision'),
            'software_engineer': ('request', 'criteria', 'criteria_digest', 'branch', 'issue', 'pr',
                                  'base_sha', 'repair_attempts', 'defects'),
            'qa_engineer': ('criteria', 'criteria_digest', 'branch', 'pr'),
            'integration_engineer': ('criteria_digest', 'base_sha', 'branch', 'pr', 'qa_evidence',
                                     'staging_required'),
            'release_manager': ('criteria_digest', 'branch', 'pr', 'qa_evidence',
                                'integration_evidence', 'staging_evidence'),
        }
        return {**values, **{field: item[field] for field in fields[role]}}

    def _lease(self, item, operation, *, reclaimed):
        return {
            'assignment_id': item['assignment_id'], 'role': operation['role'],
            'actor': operation['actor'], 'worker': operation['worker'],
            'operation_id': operation['operation_id'], 'token': operation['lease_token'],
            'lease_expires_at': operation['lease_expires_at'], 'reclaimed': reclaimed,
            'input': self._role_input(item, operation['role']),
        }

    def claim(self, assignment_id, worker, actor, lease_seconds=300, *, expected_role=None):
        owner = text(worker, 'Worker identity', limit=100)
        agent = text(actor, 'Agent identity', limit=100)
        if type(lease_seconds) not in (int, float) or not isfinite(lease_seconds) or not 1 <= lease_seconds <= 86400:
            raise WorkflowError('Lease duration must be between one second and one day')
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            stage = _task_stage(item)
            if stage is None or (expected_role is not None and stage[0] != expected_role):
                return None
            role, state = stage
            if (self.operators is not None and agent in self.operators) or any(
                approval['human'].casefold() == agent.casefold() for approval in item['approvals']
            ):
                raise WorkflowError('An operator identity cannot be assigned agent execution')
            other_role = db.execute(
                "SELECT 1 FROM audit_events WHERE assignment_id=? "
                "AND event IN ('operation_claimed', 'operation_reclaimed') AND lower(actor)=lower(?) "
                "AND json_extract(data, '$.role')<>?",
                (assignment_id, agent, role),
            ).fetchone()
            if other_role:
                raise WorkflowError('Independent roles require distinct agent identities')

            now = self.clock()
            existing = db.execute(
                'SELECT * FROM operations WHERE operation_id = ?', (item['operation_id'],)
            ).fetchone() if item['operation_id'] else None
            if existing and existing['outcome'] == 'leased' and existing['lease_expires_at'] > now:
                if existing['worker'] == owner and existing['actor'] == agent:
                    return self._lease(item, existing, reclaimed=True)
                return None

            operation_id = existing['operation_id'] if existing else uuid4().hex
            token = uuid4().hex
            expiry = now + lease_seconds
            reclaimed = bool(existing and (existing['outcome'] == 'leased' or existing['delivery_uncertain']))
            if existing:
                db.execute(
                    "UPDATE operations SET actor=?, worker=?, lease_token=?, lease_expires_at=?, "
                    "outcome='leased', delivery_uncertain=? WHERE operation_id=?",
                    (agent, owner, token, expiry, int(reclaimed), operation_id),
                )
            else:
                db.execute(
                    "INSERT INTO operations(operation_id, assignment_id, stage, role, actor, worker, "
                    "lease_token, lease_expires_at, outcome) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'leased')",
                    (operation_id, assignment_id, state, role, agent, owner, token, expiry),
                )
            item.update(operation_id=operation_id, assigned_agent=agent, state=state)
            operation = db.execute('SELECT * FROM operations WHERE operation_id=?', (operation_id,)).fetchone()
            self._event(db, item, 'operation_reclaimed' if reclaimed else 'operation_claimed', agent,
                        {'operation_id': operation_id, 'role': role, 'worker': owner, 'state': state,
                         'candidate_sha': item['candidate_sha'], 'criteria_digest': item['criteria_digest'],
                         'lease_expires_at': expiry})
            return self._lease(item, operation, reclaimed=reclaimed)

    def _operation(self, db, token):
        row = db.execute('SELECT * FROM operations WHERE lease_token=?', (token,)).fetchone()
        if row is None:
            raise WorkflowError('Unknown or superseded operation lease')
        return row

    def _check_lease(self, item, row):
        if (row['outcome'] != 'leased' or row['lease_expires_at'] <= self.clock()
                or item['operation_id'] != row['operation_id'] or item['state'] != row['stage']):
            raise WorkflowError('Operation lease is expired, cancelled or inactive')

    def bind_executor(self, token, binding):
        """Atomically pin an unfinished operation to its original delivery namespace."""
        binding = text(binding, 'Executor binding', limit=256)
        with self._transaction() as db:
            run = self._operation(db, token)
            item = self._item(db, run['assignment_id'])
            self._check_lease(item, run)
            if _check_binding(db, item, binding):
                return item
            return self._event(db, item, 'executor_bound', run['actor'], {
                'operation_id': run['operation_id'], 'binding': binding,
            })

    def authorize_spool(self, assignment, binding, path):
        """Check a delivery namespace before leasing work or reading its files."""
        with self._transaction(write=False) as db:
            item = self._item(db, assignment)
            _check_binding(db, item, binding)
            _check_spool_records(db, item, path)

    def _remember_spool_record(self, db, item, run, name, digest):
        operation = run['operation_id']
        for row in _operation_audit(db, item['assignment_id'], operation, 'spool_recorded'):
            if row['name'] == name:
                if row['sha256'] != digest:
                    raise WorkflowError('A spool record conflicts with its recorded digest')
                return item
        return self._event(db, item, 'spool_recorded', run['actor'], {
            'operation_id': operation, 'name': name, 'sha256': digest,
        })

    def remember_spool_record(self, token, name, digest):
        with self._transaction() as db:
            run = self._operation(db, token)
            item = self._item(db, run['assignment_id'])
            # A slow command may publish after its lease expires. Its fenced
            # result remains available for the next positively identified lease.
            if (item['operation_id'] == run['operation_id'] and run['outcome'] == 'leased'):
                self._remember_spool_record(db, item, run, name, digest)

    def record_spool_response(self, operation, binding, path, digest, publish):
        """Authorize a supervisor response against the local workflow and spool."""
        with self._transaction() as db:
            run = db.execute('SELECT * FROM operations WHERE operation_id=?', (operation,)).fetchone()
            if run is None or run['outcome'] == 'cancelled':
                raise WorkflowError('This operation cannot accept a response')
            item = self._item(db, run['assignment_id'])
            delivery = dict(item, operation_id=operation)
            if not _check_binding(db, delivery, binding, match_mode=False):
                raise WorkflowError('This operation has no recorded spool binding')
            _check_spool_records(db, delivery, path, recovered_response=True)
            publish()
            self._remember_spool_record(db, item, run, 'response.json', digest)

    @staticmethod
    def _blocked(item, prior_state, reason, *, retryable=True, ambiguous=False):
        item.update(
            state='blocked', assigned_agent=None,
            blocker={'reason': reason, 'prior_state': prior_state, 'retryable': retryable,
                     'ambiguous': ambiguous},
        )

    def fail(self, token, reason, ambiguous=False):
        reason = text(reason, 'Execution blocker')
        if type(ambiguous) is not bool:
            raise WorkflowError('Ambiguous delivery must be true or false')
        with self._transaction() as db:
            run = self._operation(db, token)
            item = self._item(db, run['assignment_id'])
            self._check_lease(item, run)
            ambiguous = bool(ambiguous or run['delivery_uncertain'])
            db.execute(
                "UPDATE operations SET outcome='retry', delivery_uncertain=? WHERE operation_id=?",
                (int(ambiguous), run['operation_id']),
            )
            self._blocked(item, run['stage'], reason, ambiguous=ambiguous)
            return self._event(db, item, 'execution_blocked', run['actor'], {
                'operation_id': run['operation_id'], 'role': run['role'], 'reason': reason,
                'ambiguous': ambiguous, 'repair_attempts': item['repair_attempts'],
            })

    def resume(self, assignment_id, human, reconciled=False, reason=''):
        if type(reconciled) is not bool:
            raise WorkflowError('Reconciliation must be explicitly true or false')
        reason = text(reason, 'Resume reason') if reason else ''
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            actor = self._actor(db, human)
            if item['state'] in TERMINAL:
                raise WorkflowError('A terminal assignment cannot resume')
            if item['state'] != 'blocked':
                return item
            blocker = item['blocker']
            if not blocker['retryable']:
                raise WorkflowError('This blocker requires human escalation beyond the current workflow')
            if blocker['ambiguous'] and not reconciled:
                raise WorkflowError('Reconcile the external operation before resuming')
            item.update(state=blocker['prior_state'], blocker=None)
            return self._event(db, item, 'resumed', actor, {
                'state': item['state'], 'reconciled': reconciled, 'operation_id': item['operation_id'],
                'reason': reason,
            })

    def complete(self, token, output, external_id=None, *, verified_ci=None):
        if external_id is not None:
            external_id = text(external_id, 'External receipt ID', limit=250)
        reported_candidate = output.get('candidate_sha') if isinstance(output, dict) else None
        ci = _ci_evidence(verified_ci, reported_candidate)
        receipt = _digest({'output': output, 'external_id': external_id, 'verified_ci': ci})
        with self._transaction() as db:
            run = self._operation(db, token)
            item = self._item(db, run['assignment_id'])
            if run['outcome'] == 'completed':
                if run['receipt'] == receipt:
                    return item
                raise WorkflowError('Operation already completed with a different receipt')
            self._check_lease(item, run)
            old_state = item['state']
            result = validate_output(
                output, item['assignment_id'], run['role'], item['candidate_sha'],
                item['criteria'], item['criteria_digest'],
            )
            if run['role'] == 'integration_engineer' and result['result'] == 'pass':
                if ci is None or ci.get('result') != 'pass':
                    raise WorkflowError('Integration requires verified passing exact-candidate CI')
            elif ci is not None:
                raise WorkflowError('Trusted CI evidence is accepted only for a passing integration handoff')

            self._advance(item, run['role'], result, ci)
            item.update(operation_id=None, assigned_agent=None)
            db.execute(
                "UPDATE operations SET outcome='completed', receipt=? WHERE operation_id=?",
                (receipt, run['operation_id']),
            )
            return self._event(db, item, 'handoff_completed', run['actor'], {
                'operation_id': run['operation_id'], 'external_id': external_id,
                'previous_state': old_state, 'state': item['state'],
                'output': result, 'verified_ci': ci, 'repair_attempts': item['repair_attempts'],
            })

    def _advance(self, item, role, output, ci):
        state = item['state']
        result = output['result']
        if state == 'repair_in_progress' and result != 'blocked':
            item['repair_attempts'] += 1
        if role == 'qa_engineer' and result == 'fail':
            item['defects'] = output['details']['defects']
            if item['repair_attempts'] >= REPAIR_LIMIT:
                self._blocked(item, 'qa_failed', 'Repair limit reached. Escalate to the product owner.',
                              retryable=False)
            else:
                item['state'] = 'qa_failed'
            return
        if result != 'pass':
            reason = '; '.join(output['blockers']) if output['blockers'] else output['next_action']
            retryable = not (state == 'repair_in_progress' and item['repair_attempts'] >= REPAIR_LIMIT)
            self._blocked(item, state, reason, retryable=retryable)
            return

        if role == 'product_architect':
            item['criteria'] = output['details']['criteria']
            item['required_gates'] = sorted(set(item['required_gates']) | set(output['details']['required_gates']))
            item['criteria_digest'] = _digest({
                'request': item['request'], 'criteria': item['criteria'],
                'requirements_revision': item['requirements_revision'], 'required_gates': item['required_gates'],
            })
            item['state'] = 'awaiting_requirements_approval'
        elif role == 'software_engineer':
            candidate = output['candidate_sha']
            if candidate == item['candidate_sha']:
                raise WorkflowError('Engineering must hand off a new candidate SHA')
            _invalidated_candidate_evidence(item)
            item.update(candidate_sha=candidate, state='qa_in_progress')
        elif role == 'qa_engineer':
            item.update(qa_evidence=output['evidence'], state='integration_in_progress', defects=[])
        elif role == 'integration_engineer':
            item['integration_evidence'] = {'ci': ci, 'role_evidence': output['evidence']}
            item['state'] = 'awaiting_staging' if item['staging_required'] else 'awaiting_release_approval'
        elif role == 'release_manager':
            item['release_evidence'] = {
                'candidate_sha': item['candidate_sha'], 'criteria_digest': item['criteria_digest'],
                'qa': item['qa_evidence'], 'integration': item['integration_evidence'],
                'staging': item['staging_evidence'], 'release_review': output['evidence'],
            }

    def approve(self, assignment_id, gate, human, *, candidate_sha=None, reason=''):
        reason = text(reason, 'Approval reason') if reason else ''
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            if any(approval['valid'] and approval['gate'] == gate
                   and approval['candidate_sha'] == candidate_sha and approval['human'] == operator
                   for approval in item['approvals']):
                return item
            digest = None
            if gate == 'release':
                revision(candidate_sha)
                if (item['state'] != 'awaiting_release_approval' or item['release_evidence'] is None
                        or item['candidate_sha'] != candidate_sha):
                    raise WorkflowError('Release approval requires the verified, current candidate SHA and evidence')
                digest = _digest(item['release_evidence'])
            else:
                if (gate not in ('requirements', *item['required_gates'])
                        or item['state'] != 'awaiting_requirements_approval' or candidate_sha is not None):
                    raise WorkflowError('This human gate is not pending')
            approval = {
                'gate': gate, 'human': operator, 'reason': reason, 'candidate_sha': candidate_sha,
                'criteria_digest': item['criteria_digest'], 'evidence_digest': digest,
                'timestamp': self.clock(), 'valid': True,
            }
            item['approvals'].append(approval)
            if gate != 'release':
                accepted = {entry['gate'] for entry in item['approvals'] if entry['valid']}
                if {'requirements', *item['required_gates']} <= accepted:
                    item['state'] = 'approved'
            return self._event(db, item, 'approved', operator, approval)

    def revise_requirements(self, assignment_id, human, request, reason):
        request = text(request, 'Revised feature request')
        reason = text(reason, 'Requirements revision reason')
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            if item['state'] != 'awaiting_requirements_approval':
                raise WorkflowError('Requirements may be revised before approval only. Open a new assignment for approved scope changes.')
            if item['request'] == request:
                raise WorkflowError('A requirements revision requires a materially different request')
            original_digest = item['criteria_digest']
            for approval in item['approvals']:
                approval['valid'] = False
            item.update(
                request=request, state='requirements_in_progress', criteria=[], criteria_digest=None,
                requirements_revision=item['requirements_revision'] + 1,
            )
            return self._event(db, item, 'requirements_revised', operator, {
                'request': request, 'previous_criteria_digest': original_digest, 'reason': reason,
                'requirements_revision': item['requirements_revision'],
            })

    def record_staging(self, assignment_id, human, evidence):
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            staging = evidence_item(evidence, item['candidate_sha'], required_kind='staging')
            if item['staging_evidence'] == staging:
                return item
            if item['state'] != 'awaiting_staging' or staging.get('result') != 'pass':
                raise WorkflowError('Staging confirmation requires passing evidence for the awaiting candidate')
            item.update(staging_evidence=staging, state='awaiting_release_approval')
            return self._event(db, item, 'staging_verified', operator, staging)

    def replace_candidate(self, assignment_id, human, candidate_sha, reason):
        candidate = revision(candidate_sha)
        reason = text(reason, 'Candidate change reason')
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            if item['state'] not in {'qa_in_progress', 'integration_in_progress', 'awaiting_staging',
                                      'awaiting_release_approval'}:
                raise WorkflowError('A candidate can only be replaced during candidate verification')
            if item['candidate_sha'] == candidate:
                return item
            if item['operation_id'] is not None:
                raise WorkflowError('Reconcile the active role operation before replacing a candidate')
            old = item['candidate_sha']
            _invalidated_candidate_evidence(item)
            item.update(candidate_sha=candidate, state='qa_in_progress')
            return self._event(db, item, 'candidate_replaced', operator, {
                'old_candidate_sha': old, 'candidate_sha': candidate, 'reason': reason,
            })

    def mark_released(self, assignment_id, human, *, candidate_sha, reason=''):
        candidate = revision(candidate_sha)
        reason = text(reason, 'Release record reason') if reason else ''
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            if item['state'] == 'released' and item['candidate_sha'] == candidate:
                return item
            if (item['state'] != 'awaiting_release_approval' or item['candidate_sha'] != candidate
                    or not item['release_evidence']):
                raise WorkflowError('The exact candidate is not ready for a release record')
            digest = _digest(item['release_evidence'])
            if not any(approval['valid'] and approval['gate'] == 'release'
                       and approval['candidate_sha'] == candidate and approval['evidence_digest'] == digest
                       for approval in item['approvals']):
                raise WorkflowError('A current human release approval is required')
            item.update(state='released', release_status='recorded')
            return self._event(db, item, 'release_recorded', operator, {
                'candidate_sha': candidate, 'evidence_digest': digest, 'reason': reason,
            })

    def cancel(self, assignment_id, human, reason):
        reason = text(reason, 'Cancellation reason')
        with self._transaction() as db:
            item = self._item(db, assignment_id)
            operator = self._actor(db, human)
            if item['state'] == 'cancelled':
                return item
            if item['state'] == 'released':
                raise WorkflowError('A released assignment cannot be cancelled')
            operation = item['operation_id']
            if operation is not None:
                db.execute("UPDATE operations SET outcome='cancelled' WHERE operation_id=?", (operation,))
            for approval in item['approvals']:
                if approval['gate'] == 'release':
                    approval['valid'] = False
            item.update(state='cancelled', operation_id=None, assigned_agent=None, release_status='cancelled')
            return self._event(db, item, 'cancelled', operator, {
                'reason': reason, 'cancelled_operation_id': operation,
            })
