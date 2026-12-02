"""Exercise automatic routing with simulated role outputs from a local worker."""
import sys

from orchestration.contracts import ROLES
from orchestration.core import Store
from orchestration.execution import CommandExecutor, drive


SCRIPT = """
import json
import sys

request = json.load(sys.stdin)['input']
role = request['role']
candidate = request['candidate_sha']
result = 'pass'
details = {}
if role == 'product_architect':
    details = {'criteria': [{'id': 'AC-1', 'description': 'Synthetic expected result.'}]}
elif role == 'software_engineer':
    candidate = 'c' * 40 if candidate else 'b' * 40
elif role == 'qa_engineer':
    if candidate == 'b' * 40:
        result = 'fail'
        details = {'defects': [{'criterion_id': 'AC-1', 'expected': 'Synthetic expected',
                               'actual': 'Synthetic mismatch', 'reproduce': 'Run the scripted fixture.'}]}
    details['criteria_results'] = {'AC-1': result}
evidence = [] if candidate is None else [
    {'kind': 'test', 'ref': 'https://example.invalid/synthetic-test', 'candidate_sha': candidate}
]
json.dump({
    'contract_version': 1, 'assignment_id': request['assignment_id'], 'role': role,
    'candidate_sha': candidate, 'work_performed': 'Simulated role output from a test worker.',
    'evidence': evidence, 'result': result, 'next_action': 'Return to the workflow.',
    'blockers': [], 'details': details,
}, sys.stdout)
"""


def test_command_runner_routes_a_simulated_defect_until_release_review(tmp_path):
    database = tmp_path / 'workflow.sqlite3'
    worker = tmp_path / 'worker.py'
    worker.write_text(SCRIPT, encoding='utf-8')
    actors = {role: f'synthetic-{role}' for role in ROLES}
    workloads = {
        role: {'argv': [sys.executable, str(worker)], 'cwd': str(tmp_path), 'cost_free': True}
        for role in ROLES
    }
    store = Store(database, operators=['synthetic-owner'])
    store.submit('synthetic-runner', 'Exercise routing with simulated outputs.', 'feature/synthetic')
    runner = CommandExecutor(tmp_path / 'spool', workloads)
    assert drive(store, 'synthetic-runner', runner, actors)['assignment']['state'] == (
        'awaiting_requirements_approval'
    )
    store.approve('synthetic-runner', 'requirements', 'synthetic-owner')

    paused = drive(Store(database), 'synthetic-runner', runner, actors)
    assert paused['assignment']['state'] == 'integration_in_progress'
    assert 'verification_blocker' in paused
    before = paused['pending_operation']

    def verify_ci(item):
        assert item['candidate_sha'] == 'c' * 40
        return {'kind': 'ci', 'ref': 'https://example.invalid/synthetic-checks',
                'candidate_sha': item['candidate_sha'], 'result': 'pass'}

    reopened = Store(database)
    reviewed = drive(reopened, 'synthetic-runner', runner, actors, verify_ci=verify_ci)['assignment']
    assert reviewed['candidate_sha'] == 'c' * 40
    assert reviewed['repair_attempts'] == 1
    assert reviewed['state'] == 'awaiting_release_approval'
    assert reviewed['release_evidence']['candidate_sha'] == 'c' * 40
    handoffs = [event for event in reopened.history('synthetic-runner')
                if event['event'] == 'handoff_completed']
    assert [event['data']['output']['role'] for event in handoffs] == [
        'product_architect', 'software_engineer', 'qa_engineer', 'software_engineer',
        'qa_engineer', 'integration_engineer', 'release_manager',
    ]
    assert handoffs[-2]['data']['operation_id'] == before
    assert len(list((tmp_path / 'spool').glob('*/started'))) == len(handoffs)
