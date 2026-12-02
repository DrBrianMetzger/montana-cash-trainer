"""Versioned, isolated workflow and spool snapshots for trusted operators."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from .contracts import ROLES
from .core import SCHEMA, SCHEMA_VERSION, Store, WorkflowError, _digest, _json
from .execution import (
    MAX_MESSAGE, OPERATION_ID, SPOOL_ID_FILE, SPOOL_TEMP_PREFIX, START_RECORD, _write_once,
    directory_lock, path_identity, read_spool_id, workflow_lock,
)


VERSION = 1
DATABASE = 'workflow.sqlite'
MANIFEST = 'manifest.json'
SPOOL_MARKER = f'spool/{SPOOL_ID_FILE}'
RECORD_NAMES = {'request.json', 'response.json', 'started'}
MAX_FILES = 4096
MAX_BYTES = 128 * 1024 * 1024
SHA256 = re.compile(r'[0-9a-f]{64}')
SPOOL_ID = re.compile(r'[0-9a-f]{32}')


def _hash(raw):
    return sha256(raw).hexdigest()


def _member_name(name):
    pieces = name.split('/')
    return (name in {MANIFEST, DATABASE, SPOOL_MARKER}
            or (len(pieces) == 3 and pieces[0] == 'spool'
                and OPERATION_ID.fullmatch(pieces[1]) and pieces[2] in RECORD_NAMES))


def _describe(records):
    return {name: {'bytes': len(raw), 'sha256': _hash(raw)} for name, raw in records.items()}


def _bounded_read(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise WorkflowError('A checkpoint component is missing, oversized, or not a regular file')
    return path.read_bytes()


def _read_spool(path, *, proposed_marker=None):
    records = {SPOOL_MARKER: proposed_marker or _bounded_read(path / SPOOL_ID_FILE, 33)}
    total = len(records[SPOOL_MARKER])
    for slot in path.iterdir():
        if slot.name == SPOOL_ID_FILE or slot.name.startswith(SPOOL_TEMP_PREFIX):
            continue
        if slot.is_symlink() or not slot.is_dir() or not OPERATION_ID.fullmatch(slot.name):
            raise WorkflowError('The spool contains unrelated files or an invalid operation directory')
        files = [file for file in slot.iterdir() if not file.name.startswith(SPOOL_TEMP_PREFIX)]
        if not files or any(file.name not in RECORD_NAMES for file in files):
            raise WorkflowError('The spool contains an empty operation or unrelated files')
        for file in files:
            raw = _bounded_read(file, MAX_MESSAGE)
            total += len(raw)
            if len(records) >= MAX_FILES - 2 or total > MAX_BYTES:
                raise WorkflowError('Checkpoint exceeds supported limits')
            records[f'spool/{slot.name}/{file.name}'] = raw
    return records


def _object(raw):
    def unique(pairs):
        parsed = {}
        for key, value in pairs:
            if key in parsed:
                raise WorkflowError('Duplicate keys in a checkpoint JSON object')
            parsed[key] = value
        return parsed

    obj = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise WorkflowError('Checkpoint JSON record must contain an object')
    return obj


def _schema(db):
    return list(db.execute('SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY name'))


def _database_state(db):
    if (db.execute('PRAGMA user_version').fetchone()[0] != SCHEMA_VERSION
            or db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]
            or db.execute('PRAGMA foreign_key_check').fetchone() is not None):
        raise WorkflowError('Checkpoint SQLite integrity check failed')
    with closing(sqlite3.connect(':memory:')) as reference:
        reference.executescript(SCHEMA)
        if _schema(db) != _schema(reference):
            raise WorkflowError('Checkpoint database schema does not match the workflow store')
    return {
        'assignments': list(db.execute('SELECT * FROM assignments ORDER BY assignment_id')),
        'operations': list(db.execute('SELECT * FROM operations ORDER BY operation_id')),
        'audit': list(db.execute('SELECT * FROM audit_events ORDER BY assignment_id, version')),
    }


@contextmanager
def _read_database(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        yield db


def _logical_state(path):
    with _read_database(path) as db:
        return _database_state(db)


def _verify_approvals(item, events):
    approvals, agents = [], set(ROLES)
    requirements_revision = 1
    request = events[0][2]['request']
    for event, actor, data in events:
        if event in {'operation_claimed', 'operation_reclaimed'}:
            agents.add(actor.casefold())
        elif event == 'approved':
            if actor != data['human'] or actor.casefold() in agents or data['valid'] is not True:
                raise WorkflowError('Checkpoint contains an invalid human approval audit record')
            approvals.append(dict(data))
        elif event == 'requirements_revised':
            request = data['request']
            requirements_revision += 1
            if data['requirements_revision'] != requirements_revision:
                raise WorkflowError('Checkpoint contains a nonsequential requirements revision')
            for approval in approvals:
                approval['valid'] = False
        elif (event in {'candidate_replaced', 'cancelled'} or
              (event == 'handoff_completed' and data['output']['role'] == 'software_engineer'
               and data['output']['result'] == 'pass')):
            for approval in approvals:
                if approval['gate'] == 'release':
                    approval['valid'] = False
    if (approvals != item['approvals'] or requirements_revision != item['requirements_revision']
            or item['request'] != request):
        raise WorkflowError('Checkpoint approvals or requirements revision do not match the audit')
    if item['criteria_digest'] is not None:
        fields = ('request', 'criteria', 'requirements_revision', 'required_gates')
        if item['criteria_digest'] != _digest({key: item[key] for key in fields}):
            raise WorkflowError('Checkpoint criteria do not match the approved revision')
    stage = item['blocker']['prior_state'] if item['state'] == 'blocked' else item['state']
    if stage not in {'submitted', 'requirements_in_progress', 'awaiting_requirements_approval', 'cancelled'}:
        accepted = {entry['gate'] for entry in approvals if entry['valid']
                    and entry['criteria_digest'] == item['criteria_digest']}
        if item['criteria_digest'] is None or not {'requirements', *item['required_gates']} <= accepted:
            raise WorkflowError('Checkpoint is missing the current approved requirements gates')


def _summarize(state, manifest, records):
    assignments, operations = {}, {}
    for key, version, raw in state['assignments']:
        item = _object(raw)
        if item['assignment_id'] != key or item['version'] != version:
            raise WorkflowError('Checkpoint assignment identity or audit sequence is inconsistent')
        assignments[key] = {'item': item, 'events': [], 'operations': [], 'attachment': None}
    for row in state['operations']:
        operation, key, *_ = row
        if key not in assignments or not OPERATION_ID.fullmatch(operation):
            raise WorkflowError('Checkpoint operation is linked to an invalid assignment or operation ID')
        operations[operation] = {'row': row, 'assign': key, 'claims': [],
                                 'binding': None, 'handoff': None, 'records': {}}
        assignments[key]['operations'].append(operation)

    for key, version, event, actor, _, raw in state['audit']:
        assignment = assignments[key]
        data = _object(raw)
        if version != len(assignment['events']) + 1 or (version == 1 and event != 'submitted'):
            raise WorkflowError('Checkpoint audit sequence is inconsistent')
        assignment['events'].append((event, actor, data))
        operation = data.get('operation_id')
        if operation is not None and (operation not in operations or operations[operation]['assign'] != key):
            raise WorkflowError('Checkpoint audit refers to an invalid operation')
        if event in {'operation_claimed', 'operation_reclaimed'}:
            operations[operation]['claims'].append((actor, data))
        elif event == 'spool_reattached':
            assignment['attachment'] = data
        elif event == 'executor_bound':
            entry = operations[operation]
            if entry['binding'] is not None:
                raise WorkflowError('Checkpoint contains conflicting executor bindings')
            entry['binding'] = data['binding']
        elif event == 'spool_recorded':
            entry = operations[operation]
            name = data['name']
            if name in entry['records'] or name not in RECORD_NAMES or not SHA256.fullmatch(data['sha256']):
                raise WorkflowError('Checkpoint contains invalid spool audit records')
            entry['records'][name] = data['sha256']
        elif event == 'handoff_completed':
            operations[operation]['handoff'] = data

    summary = {}
    for key, assignment in assignments.items():
        item = assignment['item']
        if len(assignment['events']) != item['version']:
            raise WorkflowError('Checkpoint audit sequence does not match its assignment')
        _verify_approvals(item, assignment['events'])
        active = item['operation_id']
        if active is not None and active not in assignment['operations']:
            raise WorkflowError('Checkpoint active operation is linked to a different assignment')
        attachment = assignment['attachment']
        if attachment and (attachment['spool_id'] != manifest['spool_id']
                           or attachment['to_path_sha256'] != manifest['spool_path_sha256']):
            raise WorkflowError('Checkpoint does not contain the attached spool')
        summary[key] = {'audit_sequence': item['version'], 'operations': assignment['operations']}

    record_lists = {}
    for name, raw in records.items():
        if name in {DATABASE, SPOOL_MARKER}:
            continue
        _, operation, payload = name.split('/')
        if operation not in operations or operations[operation]['binding'] is None:
            raise WorkflowError('Checkpoint spool contains a record without a linked operation')
        record_lists.setdefault(operation, {})[payload] = raw

    for operation, entry in operations.items():
        _, key, stage, role, actor, worker, _, _, outcome, _, receipt = entry['row']
        assignment = assignments[key]
        is_active = assignment['item']['operation_id'] == operation
        claims = entry['claims']
        if (not claims or any((data['state'], data['role']) != (stage, role) for _, data in claims)
                or (claims[-1][0], claims[-1][1]['worker']) != (actor, worker)
                or (is_active != (outcome in {'leased', 'retry'}))
                or (bool(entry['handoff']) != (outcome == 'completed'))
                or outcome not in {'leased', 'retry', 'cancelled', 'completed'}):
            raise WorkflowError('Checkpoint operation does not match its claims or handoff')
        if not entry['binding']:
            continue
        attached = assignment['attachment']
        parts = entry['binding'].split(':')
        if (len(parts) not in {2, 3} or parts[0] not in {'SpoolExecutor', 'CommandExecutor'}
                or not SHA256.fullmatch(parts[1])
                or (len(parts) == 3 and parts[2] != manifest['spool_id'])
                or (not attached and parts[1] != manifest['spool_path_sha256'])):
            raise WorkflowError('Checkpoint does not contain the operation’s bound spool')
        messages = record_lists.get(operation, {})
        if 'request.json' not in messages:
            raise WorkflowError('Checkpoint spool is missing a bound operation request')
        if (len(parts) == 2 and parts[0] == 'CommandExecutor'
                and assignment['item']['operation_id'] == operation
                and not {'started', 'response.json'}.intersection(messages)):
            raise WorkflowError('Legacy command dispatch cannot be confirmed; reconcile before export or restore')
        expected = dict(attached['records'].get(operation, {})) if attached else {}
        expected.update(entry['records'])
        if any(name not in messages or _hash(messages[name]) != digest for name, digest in expected.items()):
            raise WorkflowError('Checkpoint contains a missing or corrupt journaled spool record')
        request = _object(messages['request.json'])
        task = request['input']
        if (request['operation_id'] != operation or request['role'] != role
                or task['assignment_id'] != key or task['role'] != role
                or task['candidate_sha'] != claims[0][1]['candidate_sha']
                or ('criteria_digest' in task and task['criteria_digest'] != claims[0][1]['criteria_digest'])):
            raise WorkflowError('Checkpoint spool request has an invalid operation or assignment link')
        if 'started' in messages and (parts[0] != 'CommandExecutor' or messages['started'] != START_RECORD):
            raise WorkflowError('Checkpoint has an invalid command reservation')
        if 'response.json' in messages:
            response = _object(messages['response.json'])
            if response['assignment_id'] != key or response['role'] != role:
                raise WorkflowError('Checkpoint spool response has an invalid assignment link')
            if entry['handoff']:
                handoff = entry['handoff']
                actual = _digest({'output': response, 'external_id': handoff['external_id'],
                                  'verified_ci': handoff['verified_ci']})
                if actual != receipt:
                    raise WorkflowError('Checkpoint response does not match the accepted receipt')
        elif entry['handoff']:
            raise WorkflowError('Checkpoint spool is missing the accepted operation response')
    return summary


def _validate(manifest, records, db_path):
    required = {'format_version', 'spool_id', 'spool_path_sha256', 'database_sha256', 'assignments', 'files'}
    if (manifest.keys() != required or type(manifest['format_version']) is not int
            or manifest['format_version'] != VERSION
            or not SPOOL_ID.fullmatch(manifest['spool_id'])
            or not SHA256.fullmatch(manifest['spool_path_sha256'])):
        raise WorkflowError('Unsupported or invalid checkpoint manifest')
    if (DATABASE not in records or records.get(SPOOL_MARKER) != (manifest['spool_id'] + '\n').encode()
            or _describe(records) != manifest['files']):
        raise WorkflowError('Checkpoint file membership or checksum is invalid')
    state = _logical_state(db_path)
    if _digest(state) != manifest['database_sha256'] or _summarize(state, manifest, records) != manifest['assignments']:
        raise WorkflowError('Checkpoint manifest does not match the workflow history')
    return state


def _load(bundle):
    with ZipFile(bundle) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if (not names or len(names) > MAX_FILES or len(set(names)) != len(names)
                or MANIFEST not in names or DATABASE not in names or SPOOL_MARKER not in names
                or sum(entry.file_size for entry in entries) > MAX_BYTES):
            raise WorkflowError('Checkpoint has invalid or oversized archive membership')
        for entry in entries:
            limit = MAX_BYTES if entry.filename in {DATABASE, MANIFEST} else MAX_MESSAGE
            if not _member_name(entry.filename) or entry.file_size > limit:
                raise WorkflowError('Checkpoint contains an unrecognized or oversized member')
        records = {name: archive.read(name) for name in names}
    manifest = _object(records.pop(MANIFEST))
    return manifest, records


def _private_write(path, raw):
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb',
    ) as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_bundle(bundle):
    try:
        manifest, records = _load(bundle)
        with TemporaryDirectory(prefix='mct-checkpoint-validate-') as temp:
            db_path = Path(temp) / DATABASE
            _private_write(db_path, records[DATABASE])
            _validate(manifest, records, db_path)
        return manifest, records
    except (BadZipFile, sqlite3.Error, ValueError, KeyError, TypeError, OverflowError) as exc:
        if isinstance(exc, WorkflowError):
            raise
        raise WorkflowError('Checkpoint manifest, file checksums or workflow data are invalid') from exc


def inspect(bundle):
    """Read the manifest from a fully validated checkpoint."""
    return _read_bundle(bundle)[0]


def export(store, spool_path, bundle):
    spool = Path(spool_path).resolve()
    bundle = Path(bundle).absolute()
    bundle = bundle.parent.resolve() / bundle.name
    if bundle.is_relative_to(spool):
        raise WorkflowError('Export the checkpoint outside its source spool')
    with (workflow_lock(store.path), directory_lock(spool), store._transaction(),
          TemporaryDirectory(prefix='mct-checkpoint-export-') as temp):
        if bundle.exists() or bundle.is_symlink():
            raise WorkflowError('Checkpoint export destination already exists')
        db_path = Path(temp) / DATABASE
        # The separate read connection avoids backup self-deadlock. BEGIN
        # IMMEDIATE on the store bars writers throughout the SQLite backup.
        with _read_database(store.path) as source, closing(sqlite3.connect(db_path)) as target:
            source.backup(target)
            # Drop unused pages so a portable backup contains current
            # workflow records only.
            target.execute('PRAGMA journal_mode=DELETE')
            target.execute('VACUUM')
        marker = spool / SPOOL_ID_FILE
        proposed_id = uuid4().hex if not marker.exists() and not marker.is_symlink() else None
        records = _read_spool(spool, proposed_marker=(proposed_id + '\n').encode() if proposed_id else None)
        records[DATABASE] = _bounded_read(db_path, MAX_BYTES)
        state = _logical_state(db_path)
        manifest = {'format_version': VERSION, 'spool_id': proposed_id or read_spool_id(spool),
                    'spool_path_sha256': path_identity(spool), 'database_sha256': _digest(state),
                    'files': _describe(records)}
        manifest['assignments'] = _summarize(state, manifest, records)
        manifest_bytes = (_json(manifest) + '\n').encode()
        if sum(map(len, records.values())) + len(manifest_bytes) > MAX_BYTES:
            raise WorkflowError('Checkpoint exceeds the supported archive limit')
        with NamedTemporaryFile(dir=bundle.parent) as temp_file:
            with ZipFile(temp_file, 'w', compression=ZIP_DEFLATED) as archive:
                archive.writestr(MANIFEST, manifest_bytes)
                for name, raw in sorted(records.items()):
                    archive.writestr(name, raw)
            temp_file.flush()
            os.fsync(temp_file.fileno())
            if proposed_id:
                _write_once(marker, records[SPOOL_MARKER])
            os.link(temp_file.name, bundle)
            _sync_directory(bundle.parent)
    return manifest


def _attach(store, db, manifest, spool, human, reason):
    from .contracts import text

    operator = store._actor(db, human)
    reason = text(reason, 'Spool reattachment reason')
    new_path = path_identity(spool)
    for key, summary in manifest['assignments'].items():
        item = store._item(db, key)
        operation_records = {}
        for operation in summary['operations']:
            names = {name: manifest['files'][path]['sha256'] for name in RECORD_NAMES
                     if (path := f'spool/{operation}/{name}') in manifest['files']}
            if names:
                operation_records[operation] = names
        active = item['operation_id']
        if active:
            # Fence the old token, but keep the operation and its durable
            # delivery markers. The next claim uses the same operation ID.
            db.execute("UPDATE operations SET lease_expires_at=0 WHERE operation_id=? AND outcome='leased'",
                       (active,))
        store._event(db, item, 'spool_reattached', operator, {
            'spool_id': manifest['spool_id'], 'from_path_sha256': manifest['spool_path_sha256'],
            'to_path_sha256': new_path, 'checkpoint_sha256': _digest(manifest),
            'records': operation_records, 'reason': reason,
        })


def reattach(store, bundle, spool_path, human, reason):
    manifest, records = _read_bundle(bundle)
    spool = Path(spool_path).resolve()
    with workflow_lock(store.path), directory_lock(spool), store._transaction() as db:
        store._actor(db, human)
        if _digest(_logical_state(store.path)) != manifest['database_sha256']:
            raise WorkflowError('Checkpoint is stale or divergent from this workflow history')
        expected = {name: raw for name, raw in records.items() if name != DATABASE}
        if _read_spool(spool) != expected:
            raise WorkflowError('The proposed reattachment spool does not match the checkpoint')
        if path_identity(spool) != manifest['spool_path_sha256']:
            _attach(store, db, manifest, spool, human, reason)
    return {'status': 'attached', 'spool': str(spool), 'spool_id': manifest['spool_id']}


def _restore_files(staging, records):
    # Every member name was validated before any output path was created.
    for name, raw in records.items():
        path = staging / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        _private_write(path, raw)
    for directory in (staging / 'spool').iterdir():
        if directory.is_dir():
            _sync_directory(directory)
    _sync_directory(staging / 'spool')


def _verify_repeat(workspace, manifest, records, operators, human):
    database = workspace / DATABASE
    provenance = workspace / '.checkpoint-import'
    spool = workspace / 'spool'
    expected_spool = {name: raw for name, raw in records.items() if name != DATABASE}
    if (workspace.is_symlink() or not provenance.is_file() or provenance.is_symlink()
            or not database.is_file() or database.is_symlink() or not spool.is_dir() or spool.is_symlink()):
        raise WorkflowError('Restore destination already exists and is not the identical import')
    with workflow_lock(database), directory_lock(spool):
        saved = _object(_bounded_read(provenance, MAX_MESSAGE))
        store = Store(database, operators=operators)
        with store._transaction() as db:
            store._actor(db, human)
            if (saved['checkpoint_sha256'] != _digest(manifest)
                    or saved['restored_database_sha256'] != _digest(_logical_state(database))
                    or _read_spool(spool) != expected_spool):
                raise WorkflowError('Destination contains a newer or divergent workflow; import refused')


def import_checkpoint(bundle, destination, operators, human, reason):
    manifest, records = _read_bundle(bundle)
    workspace = Path(destination).absolute()
    workspace = workspace.parent.resolve() / workspace.name
    if human not in operators:
        raise WorkflowError('This action requires an authorized human operator')
    result = {'database': str(workspace / DATABASE), 'spool': str(workspace / 'spool'),
              'spool_id': manifest['spool_id']}
    with directory_lock(workspace.parent):
        if workspace.exists() or workspace.is_symlink():
            _verify_repeat(workspace, manifest, records, operators, human)
            return dict(result, status='already_imported')
        with TemporaryDirectory(prefix='.mct-restore-', dir=workspace.parent) as temp:
            staging = Path(temp) / 'workspace'
            staging.mkdir(mode=0o700)
            _restore_files(staging, records)
            store = Store(staging / DATABASE, operators=operators)
            with store._transaction() as db:
                _attach(store, db, manifest, workspace / 'spool', human, reason)
            provenance = {'checkpoint_sha256': _digest(manifest),
                          'restored_database_sha256': _digest(_logical_state(store.path))}
            _private_write(staging / '.checkpoint-import', (_json(provenance) + '\n').encode())
            _sync_directory(staging)
            os.rename(staging, workspace)
            _sync_directory(workspace.parent)
    return dict(result, status='imported')
