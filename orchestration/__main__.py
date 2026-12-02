"""Local operator interface for the MCT orchestration store."""
import argparse
import json
from pathlib import Path
import sqlite3

from orchestration import checkpoint
from orchestration.core import Store, WorkflowError
from orchestration.execution import CommandExecutor, ExecutionAmbiguous, ExecutionUnavailable, SpoolExecutor, drive


GATES = ('requirements', 'sensitive_data', 'database_schema', 'paid_spend', 'scope_change', 'release')
VIEWS = ('inspect', 'handoffs', 'defects', 'repairs', 'release-evidence')


def _json_file(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('An object is required.')
    return data


def _parser():
    parser = argparse.ArgumentParser(prog='python -m orchestration', description=__doc__)
    parser.add_argument('--db', help='Private workflow SQLite file outside the app checkout')
    parser.add_argument('--config', help='Trusted local operator configuration JSON')
    sub = parser.add_subparsers(dest='action', required=True)
    create = sub.add_parser('create')
    create.add_argument('assignment_id')
    create.add_argument('--request-file', required=True)
    create.add_argument('--branch', required=True)
    for flag in ('issue', 'pr'):
        create.add_argument('--' + flag, type=int)
    create.add_argument('--base-sha')
    create.add_argument('--gate', action='append', choices=GATES[1:-1], default=[])
    create.add_argument('--staging-required', action='store_true')
    sub.add_parser('list')
    for view in VIEWS:
        sub.add_parser(view).add_argument('assignment_id')
    for action in ('approve', 'cancel', 'unblock', 'record-release', 'record-staging', 'replace-candidate', 'revise-requirements'):
        command = sub.add_parser(action)
        command.add_argument('assignment_id')
        command.add_argument('--human', required=True)
        command.add_argument('--reason', required=True)
        if action == 'approve':
            command.add_argument('gate', choices=GATES)
            command.add_argument('--candidate-sha')
        if action in ('record-release', 'replace-candidate'):
            command.add_argument('--candidate-sha', required=True)
        if action == 'record-staging':
            command.add_argument('--evidence-file', required=True)
        if action == 'unblock':
            command.add_argument('--reconciled', action='store_true')
        if action == 'revise-requirements':
            command.add_argument('--request-file', required=True)
    resume = sub.add_parser('resume')
    resume.add_argument('assignment_id')
    resume.add_argument('--spool', required=True)
    resume.add_argument('--executor', choices=('spool', 'command'), default='spool')
    response = sub.add_parser('respond')
    response.add_argument('operation_id')
    response.add_argument('--spool', required=True)
    response.add_argument('--output-file', required=True)
    github = sub.add_parser('verify-github')
    github.add_argument('assignment_id')
    export = sub.add_parser('checkpoint-export')
    export.add_argument('--spool', required=True)
    export.add_argument('--checkpoint', required=True)
    for action in ('checkpoint-inspect', 'checkpoint-validate', 'checkpoint-import', 'checkpoint-reattach'):
        command = sub.add_parser(action)
        command.add_argument('checkpoint')
        if action == 'checkpoint-import':
            command.add_argument('--workspace', required=True)
        if action == 'checkpoint-reattach':
            command.add_argument('--spool', required=True)
        if action in ('checkpoint-import', 'checkpoint-reattach'):
            command.add_argument('--human', required=True)
            command.add_argument('--reason', required=True)
    return parser


def _verification(config):
    repository = config.get('repository')
    if not repository:
        return None
    from orchestration.github import GitHubReader

    def verify(state):
        if not state.get('pr'):
            raise ExecutionUnavailable('Link a draft pull request before validating GitHub evidence.')
        if not state.get('base_sha'):
            raise ExecutionUnavailable('Record an approved baseline SHA before validating test integrity.')
        reader = GitHubReader(repository)
        integrity = reader.verify_test_integrity(state['base_sha'], state['candidate_sha'])
        result = reader.verify_candidate(
            state['pr'], state['candidate_sha'], state['branch'], config.get('base_branch', 'main'),
        )
        artifact_evidence = [{'kind': 'test_integrity', 'ref': integrity['ref'],
                              'candidate_sha': state['candidate_sha'], 'result': 'pass'}]
        for check in result['checks']:
            artifact = check['artifact']
            link = {'kind': artifact['name'], 'ref': artifact['url'],
                    'candidate_sha': state['candidate_sha'], 'result': 'pass'}
            if artifact['digest']:
                link['sha256'] = artifact['digest'].removeprefix('sha256:')
            artifact_evidence.append(link)
        issue = reader.read_assignment(state['issue'])['issue'] if state.get('issue') else None
        return dict(result, issue=issue, test_integrity=integrity, artifact_evidence=artifact_evidence)

    return verify


def _run(args, store, config):
    action = args.action
    if action == 'list':
        return store.list()
    if action == 'create':
        request = Path(args.request_file).read_text(encoding='utf-8')
        return store.submit(args.assignment_id, request, args.branch, issue=args.issue,
                            pr=args.pr, base_sha=args.base_sha, required_gates=args.gate,
                            staging_required=args.staging_required)
    if action == 'respond':
        SpoolExecutor(args.spool).respond(args.operation_id, _json_file(args.output_file), store=store)
        return {'operation_id': args.operation_id, 'response_recorded': True}
    if action == 'checkpoint-export':
        return checkpoint.export(store, args.spool, args.checkpoint)
    if action == 'checkpoint-reattach':
        return checkpoint.reattach(store, args.checkpoint, args.spool, args.human, args.reason)

    assignment_id = args.assignment_id
    if action in VIEWS:
        state = store.get(assignment_id)
        if action == 'inspect':
            return state
        audit = store.history(assignment_id)
        handoffs = [event for event in audit if event['event'] == 'handoff_completed']
        if action == 'handoffs':
            records = handoffs
        elif action == 'defects':
            records = [{'candidate_sha': event['data']['output']['candidate_sha'], **defect}
                       for event in handoffs
                       for defect in event['data']['output']['details'].get('defects', [])]
        elif action == 'repairs':
            records = [event for event in handoffs if event['data']['previous_state'] == 'repair_in_progress'
                       and event['data']['output']['result'] != 'blocked']
        else:
            records = [state['release_evidence']] if state['release_evidence'] is not None else []
        return {'assignment': state, 'view': action, 'records': records, 'audit': audit}
    if action == 'verify-github':
        verify = _verification(config)
        if verify is None:
            raise ExecutionUnavailable('Configure an approved repository for GitHub verification.')
        return verify(store.get(assignment_id))
    if action == 'resume':
        executor = (CommandExecutor(args.spool, config.get('commands', {})) if args.executor == 'command'
                    else SpoolExecutor(args.spool))
        actors = config.get('actors')
        if not isinstance(actors, dict):
            raise ExecutionUnavailable('Configure supervised actor identities before starting a worker.')
        return drive(store, assignment_id, executor, actors, config.get('worker', 'operator-runner'),
                     verify_ci=_verification(config))

    if args.human not in config.get('humans', []):
        raise ExecutionUnavailable('The local operator configuration does not authorize this human identity.')
    if action == 'record-release' or (action == 'approve' and args.gate == 'release'):
        state = store.get(assignment_id)
        if state.get('pr'):
            verify = _verification(config)
            if verify is None:
                raise ExecutionUnavailable('Configure exact-head GitHub verification before finalizing a linked release.')
            evidence = verify(state)
            current = (state.get('integration_evidence') or {}).get('ci', {})
            if (current.get('ref') != evidence['ref']
                    or current.get('artifact_evidence') != evidence['artifact_evidence']):
                raise ExecutionUnavailable('GitHub verification evidence changed. Review and reverify the candidate.')
    if action == 'approve':
        return store.approve(assignment_id, args.gate, args.human,
                             candidate_sha=args.candidate_sha, reason=args.reason)
    if action == 'cancel':
        return store.cancel(assignment_id, args.human, args.reason)
    if action == 'unblock':
        return store.resume(assignment_id, args.human, reconciled=args.reconciled, reason=args.reason)
    if action == 'record-release':
        return store.mark_released(assignment_id, args.human, candidate_sha=args.candidate_sha, reason=args.reason)
    if action == 'revise-requirements':
        request = Path(args.request_file).read_text(encoding='utf-8')
        return store.revise_requirements(assignment_id, args.human, request, args.reason)
    if action == 'record-staging':
        return store.record_staging(assignment_id, args.human, _json_file(args.evidence_file))
    return store.replace_candidate(assignment_id, args.human, args.candidate_sha, reason=args.reason)


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        config = _json_file(args.config) if args.config else {}
        actors, humans = config.get('actors', {}), config.get('humans', [])
        if (not isinstance(actors, dict) or not isinstance(humans, list)
                or any(not isinstance(value, str) or not value.strip()
                       for value in [*actors.values(), *humans])
                or len({value.casefold() for value in actors.values()}) != len(actors)
                or {value.casefold() for value in actors.values()}.intersection(value.casefold() for value in humans)):
            raise ExecutionUnavailable('Human approvers and role actors must have distinct identities.')
        if args.action in ('checkpoint-inspect', 'checkpoint-validate'):
            result = checkpoint.inspect(args.checkpoint)
            if args.action == 'checkpoint-validate':
                result = {'status': 'valid', 'manifest': result}
        elif args.action == 'checkpoint-import':
            result = checkpoint.import_checkpoint(args.checkpoint, args.workspace, humans, args.human, args.reason)
        elif args.db is None:
            parser.error('--db is required for this action')
        else:
            if args.action in ('checkpoint-export', 'checkpoint-reattach') and not Path(args.db).is_file():
                raise WorkflowError('Checkpoint operations require an existing workflow database')
            result = _run(args, Store(args.db, operators=humans), config)
    except (WorkflowError, ExecutionUnavailable, ExecutionAmbiguous, RuntimeError) as exc:
        parser.exit(2, f'{exc}\n')
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
        parser.exit(2, 'Could not read or apply the local operator configuration or input.\n')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
