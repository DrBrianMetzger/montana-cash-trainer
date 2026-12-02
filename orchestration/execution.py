"""Durable task delivery and optional local execution of trusted role workers."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Protocol


MAX_MESSAGE = 1024 * 1024


class ExecutionUnavailable(RuntimeError):
    """The worker could not be started."""


class ExecutionAmbiguous(RuntimeError):
    """A worker may have acted without producing a usable response."""


class Executor(Protocol):
    binding: str

    def poll(self, task: dict) -> dict | None: ...


def _encode(payload):
    try:
        raw = (json.dumps(payload, sort_keys=True, allow_nan=False) + '\n').encode('utf-8')
    except (TypeError, ValueError) as exc:
        raise ExecutionUnavailable('Execution message cannot be serialized.') from exc
    if len(raw) > MAX_MESSAGE:
        raise ExecutionUnavailable('Execution message exceeds the supported size.')
    return raw


def _decode(raw):
    if len(raw) > MAX_MESSAGE:
        raise ExecutionAmbiguous('Execution response exceeds the supported size.')
    try:
        value = json.loads(raw)
    except ValueError as exc:
        raise ExecutionAmbiguous('Execution response is not valid JSON.') from exc
    if not isinstance(value, dict):
        raise ExecutionAmbiguous('Execution response must be a JSON object.')
    return value


def _write_once(path, data):
    """Publish one complete immutable message. A replay must have the same bytes."""
    with NamedTemporaryFile(dir=path.parent) as temporary:
        temporary.write(data)
        temporary.flush()
        os.fsync(temporary.fileno())
        try:
            os.link(temporary.name, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ExecutionAmbiguous('A different delivery already exists for this operation.')
            return False
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    return True


class SpoolExecutor:
    """An operator-controlled spool for supervised or separately managed workers."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
        namespace = sha256(os.fsencode(self.path)).hexdigest()
        self.binding = f'{type(self).__name__}:{namespace}'

    def _slot(self, operation_id):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', operation_id):
            raise ExecutionUnavailable('Invalid operation identifier.')
        slot = self.path / operation_id
        slot.mkdir(mode=0o700, exist_ok=True)
        return slot

    def request_path(self, operation_id):
        return self._slot(operation_id) / 'request.json'

    def respond(self, operation_id, output):
        slot = self._slot(operation_id)
        if not (slot / 'request.json').is_file():
            raise ExecutionUnavailable('No request exists for that operation.')
        _write_once(slot / 'response.json', _encode(output))

    def poll(self, task):
        slot = self._slot(task['operation_id'])
        body = {'operation_id': task['operation_id'], 'role': task['role'], 'input': task['input']}
        _write_once(slot / 'request.json', _encode(body))
        response = slot / 'response.json'
        if response.is_file():
            with response.open('rb') as reader:
                return _decode(reader.read(MAX_MESSAGE + 1))
        return None


class CommandExecutor(SpoolExecutor):
    """Invoke one explicitly configured, trusted, no-incremental-cost role command."""

    def __init__(self, path, commands, *, timeout=120):
        super().__init__(path)
        if not isinstance(commands, dict) or timeout <= 0:
            raise ExecutionUnavailable('Invalid command executor configuration.')
        self.commands = commands
        self.timeout = timeout

    def poll(self, task):
        existing = super().poll(task)
        if existing is not None:
            return existing

        config = self.commands.get(task['role'])
        if not isinstance(config, dict) or config.get('cost_free') is not True:
            raise ExecutionUnavailable('Configure a trusted, no-cost worker for this role.')
        argv, cwd = config.get('argv'), config.get('cwd')
        if (not isinstance(argv, list) or not argv or any(not isinstance(arg, str) for arg in argv)
                or not Path(argv[0]).is_absolute() or not isinstance(cwd, str)
                or not Path(cwd).is_absolute() or not Path(cwd).is_dir()):
            raise ExecutionUnavailable('Worker requires an absolute executable and working directory.')

        slot = self._slot(task['operation_id'])
        started = slot / 'started'
        if not _write_once(started, b'worker invocation reserved\n'):
            # A concurrent process may still be running the command. Publish the
            # recovered response through the spool after reconciling its outcome.
            return super().poll(task)

        try:
            with (TemporaryDirectory(prefix='mct-worker-') as home,
                  (slot / 'request.json').open('rb') as request, NamedTemporaryFile(dir=slot) as output):
                worker_env = {'PATH': os.defpath, 'HOME': home, 'LANG': 'C.UTF-8',
                              'PYTHONDONTWRITEBYTECODE': '1'}
                process = subprocess.run(
                    argv, cwd=cwd, env=worker_env, stdin=request, stdout=output,
                    stderr=subprocess.DEVNULL, timeout=self.timeout, check=False,
                )
                if process.returncode:
                    raise ExecutionAmbiguous('The worker exited without a confirmed response.')
                output.seek(0)
                result = _decode(output.read(MAX_MESSAGE + 1))
        except subprocess.TimeoutExpired as exc:
            raise ExecutionAmbiguous('The worker timed out. Reconcile before retrying.') from exc
        except (FileNotFoundError, PermissionError) as exc:
            started.unlink()
            raise ExecutionUnavailable('The configured worker could not be started.') from exc
        self.respond(task['operation_id'], result)
        return result


def drive(store, assignment_id, executor: Executor, actors, worker='operator-runner', lease_seconds=300,
          *, verify_ci=None):
    """Drive role handoffs until a gate, pending delivery, or execution failure."""
    from orchestration.core import WorkflowError

    def record_failure(task, reason, *, ambiguous=False):
        try:
            return {'assignment': store.fail(task['token'], reason, ambiguous=ambiguous)}
        except WorkflowError:
            # A fenced lease cannot block work accepted by another runner.
            return {'assignment': store.get(assignment_id)}

    while role := store.pending_role(assignment_id):
        if role not in actors:
            raise ExecutionUnavailable(f'No supervised identity was configured for {role}.')
        task = store.claim(assignment_id, worker, actors[role], lease_seconds=lease_seconds)
        if task is None:
            break
        try:
            store.bind_executor(task['token'], executor.binding)
        except WorkflowError:
            state = store.get(assignment_id)
            if state['operation_id'] != task['operation_id']:
                return {'assignment': state}
            raise
        try:
            output = executor.poll(task)
        except ExecutionUnavailable as exc:
            return record_failure(task, str(exc))
        except (ExecutionAmbiguous, OSError):
            return record_failure(
                task, 'Worker outcome is unconfirmed. Reconcile before retrying.', ambiguous=True,
            )
        if output is None:
            return {'assignment': store.get(assignment_id), 'pending_operation': task['operation_id']}
        verified_ci = None
        if role == 'integration_engineer' and output.get('result') == 'pass':
            if verify_ci is None:
                return {'assignment': store.get(assignment_id), 'pending_operation': task['operation_id'],
                        'verification_blocker': 'Configure independent exact-head CI verification.'}
            try:
                verified_ci = verify_ci(store.get(assignment_id))
            except RuntimeError:
                return {'assignment': store.get(assignment_id), 'pending_operation': task['operation_id'],
                        'verification_blocker': 'Exact-head CI evidence is unavailable or failed verification.'}
        try:
            store.complete(task['token'], output, verified_ci=verified_ci)
        except WorkflowError:
            # A late response may race a lease holder that already accepted it.
            # The token check on fail prevents that stale caller from altering state.
            return record_failure(
                task, 'Worker response could not be accepted. Reconcile before retrying.', ambiguous=True,
            )
    return {'assignment': store.get(assignment_id)}
