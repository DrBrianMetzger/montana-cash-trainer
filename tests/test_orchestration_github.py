from copy import deepcopy
from datetime import datetime
import json
import subprocess

import pytest

import orchestration.github as github


REPOSITORY = 'owner/mct'
CANDIDATE = 'a' * 40
BASE_SHA = 'b' * 40
BRANCH = 'mct-feature'
PR = 7
RUN = 154
ATTEMPT = 2
RUNS_PATH = f'actions/workflows/pr-validation.yml/runs?head_sha={CANDIDATE}&event=pull_request&per_page=100'
JOBS_PATH = f'actions/runs/{RUN}/attempts/{ATTEMPT}/jobs?per_page=100'
ARTIFACTS_PATH = f'actions/runs/{RUN}/artifacts?per_page=100'


def _now():
    return datetime.fromisoformat('2026-12-02T12:00:00Z')


@pytest.fixture
def responses():
    head = {'ref': BRANCH, 'sha': CANDIDATE, 'repo': {'full_name': REPOSITORY}}
    base = {'ref': 'main', 'sha': BASE_SHA, 'repo': {'full_name': REPOSITORY}}
    pull_request = {'number': PR, 'state': 'open', 'draft': True, 'head': head, 'base': base}
    run = {
        'id': RUN, 'run_number': 1, 'run_attempt': ATTEMPT, 'path': github.WORKFLOW_PATH,
        'head_sha': CANDIDATE, 'head_branch': BRANCH, 'event': 'pull_request',
        'status': 'completed', 'conclusion': 'success',
        'pull_requests': [deepcopy(pull_request)],
    }
    jobs, artifacts = [], []
    for sequence, (label, steps, artifact) in enumerate(github.REQUIRED_CHECKS, 1):
        jobs.append({
            'name': label, 'id': sequence, 'run_id': RUN, 'run_attempt': ATTEMPT,
            'head_sha': CANDIDATE, 'status': 'completed', 'conclusion': 'success',
            'started_at': '2026-12-02T11:45:00Z', 'completed_at': '2026-12-02T11:55:00Z',
            'steps': [{'name': name, 'status': 'completed', 'conclusion': 'success'} for name in steps],
        })
        artifacts.append({
            'id': sequence + 10, 'name': artifact, 'expired': False, 'size_in_bytes': 1234,
            'created_at': '2026-12-02T11:54:00Z', 'expires_at': '2026-12-03T12:00:00Z',
            'digest': 'sha256:' + 'c' * 64,
            'workflow_run': {'id': RUN, 'head_sha': CANDIDATE, 'head_branch': BRANCH},
        })
    return {
        f'pulls/{PR}': pull_request,
        'issues/2': {'number': 2, 'title': 'Synthetic feature', 'state': 'open'},
        RUNS_PATH: {'total_count': 1, 'workflow_runs': [run]},
        JOBS_PATH: {'total_count': 2, 'jobs': jobs},
        ARTIFACTS_PATH: {'total_count': 2, 'artifacts': artifacts},
    }


def _reader(responses):
    prefix = f'repos/{REPOSITORY}/'

    def request(endpoint):
        assert endpoint.startswith(prefix)
        return responses[endpoint.removeprefix(prefix)]

    return github.GitHubReader(REPOSITORY, request, now=_now)


def test_exact_candidate_observes_draft_workflow_jobs_and_artifacts(responses):
    result = _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)
    assert result['kind'] == 'ci' and result['result'] == 'pass'
    assert result['candidate_sha'] == CANDIDATE
    assert result['ref'] == f'https://github.com/{REPOSITORY}/actions/runs/{RUN}'
    assert result['run']['attempt'] == ATTEMPT
    assert result['pull_request']['base_sha'] == BASE_SHA
    assert result['verification_scope'] == 'github_job_and_artifact_metadata'
    assert [check['artifact']['name'] for check in result['checks']] == [
        'mct-test-results', 'mct-browser-evidence',
    ]


def test_issue_linkage_is_operator_selected_and_read_only(responses):
    linked = _reader(responses).read_assignment(2, PR)
    assert linked['issue']['url'] == f'https://github.com/{REPOSITORY}/issues/2'
    assert linked['pull_request']['url'] == f'https://github.com/{REPOSITORY}/pull/{PR}'
    responses['issues/2']['pull_request'] = {}
    with pytest.raises(github.GitHubVerificationError, match='not an issue'):
        _reader(responses).read_assignment(2)


@pytest.mark.parametrize(('key', 'value'), [
    ('state', 'closed'),
    ('draft', False),
])
def test_only_open_draft_is_eligible(responses, key, value):
    responses[f'pulls/{PR}'][key] = value
    with pytest.raises(github.GitHubVerificationError, match='open draft'):
        _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)


def test_head_sha_and_current_base_are_independent_requirements(responses):
    with pytest.raises(github.GitHubVerificationError, match='does not match'):
        _reader(responses).verify_candidate(PR, 'f' * 40, BRANCH)

    responses[f'pulls/{PR}']['base']['sha'] = '9' * 40
    with pytest.raises(github.GitHubVerificationError, match='different PR head or base'):
        _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)


def test_newer_failed_run_blocks_older_green_run(responses):
    run = deepcopy(responses[RUNS_PATH]['workflow_runs'][0])
    run.update(id=RUN + 1, run_number=2, conclusion='failure')
    responses[RUNS_PATH]['workflow_runs'].append(run)
    responses[RUNS_PATH]['total_count'] += 1
    with pytest.raises(github.GitHubVerificationError, match='latest exact-candidate'):
        _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)


def test_exact_revision_step_must_pass_even_if_job_reports_success(responses):
    responses[JOBS_PATH]['jobs'][1]['steps'][0]['conclusion'] = 'skipped'
    with pytest.raises(github.GitHubVerificationError, match='initialize isolated browser home'):
        _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)


@pytest.mark.parametrize(('field', 'value'), [
    ('expired', True),
    ('created_at', '2026-12-02T10:45:00Z'),
    ('expires_at', '2026-12-02T11:59:00Z'),
    ('workflow_run', {'id': RUN, 'head_sha': 'f' * 40, 'head_branch': BRANCH}),
])
def test_artifacts_must_match_candidate_and_successful_run_attempt(responses, field, value):
    responses[ARTIFACTS_PATH]['artifacts'][1][field] = value
    with pytest.raises(github.GitHubVerificationError, match='expired or does not match'):
        _reader(responses).verify_candidate(PR, CANDIDATE, BRANCH)


def test_pull_request_is_rechecked_after_ci_evidence(responses):
    calls = []

    def request(endpoint):
        suffix = endpoint.removeprefix(f'repos/{REPOSITORY}/')
        calls.append(suffix)
        response = deepcopy(responses[suffix])
        if suffix == f'pulls/{PR}' and calls.count(suffix) > 1:
            response['head']['sha'] = 'f' * 40
        return response

    with pytest.raises(github.GitHubVerificationError, match='changed while CI evidence'):
        github.GitHubReader(REPOSITORY, request, now=_now).verify_candidate(PR, CANDIDATE, BRANCH)


def test_default_reader_does_not_use_ambient_github_credentials(monkeypatch):
    monkeypatch.delenv('MCT_GITHUB_READ_TOKEN', raising=False)
    monkeypatch.setenv('GH_TOKEN', 'synthetic ambient token')
    with pytest.raises(github.GitHubUnavailable, match='MCT_GITHUB_READ_TOKEN'):
        github.GitHubReader(REPOSITORY).read_assignment(2)


def test_gh_transport_allows_only_get_with_dedicated_environ(monkeypatch):
    monkeypatch.setenv('MCT_GITHUB_READ_TOKEN', 'synthetic read token')
    monkeypatch.setenv('GH_TOKEN', 'synthetic ambient token')
    monkeypatch.setenv('SUPABASE_KEY', 'synthetic production distractor')
    monkeypatch.setattr(github, 'which', lambda tool: '/test/gh')

    def run(argv, **options):
        assert argv == ['/test/gh', 'api', '--hostname', 'github.com', '--method', 'GET',
                        f'repos/{REPOSITORY}/issues/2']
        env = options['env']
        assert env['GH_TOKEN'] == 'synthetic read token'
        assert env['GH_CONFIG_DIR'] == env['HOME']
        assert 'MCT_GITHUB_READ_TOKEN' not in env and 'SUPABASE_KEY' not in env
        assert options['stderr'] == subprocess.DEVNULL
        return subprocess.CompletedProcess(argv, 0, json.dumps({'number': 2, 'state': 'open'}))

    monkeypatch.setattr(github.subprocess, 'run', run)
    assert github.GitHubReader(REPOSITORY).read_assignment(2)['issue']['number'] == 2


COMPARE = f'compare/{BASE_SHA}...{CANDIDATE}?per_page=100&page=1'


@pytest.fixture
def comparison(responses):
    responses[COMPARE] = {
        'status': 'ahead',
        'base_commit': {'sha': BASE_SHA},
        'merge_base_commit': {'sha': BASE_SHA},
        'total_commits': 1,
        'commits': [{'sha': CANDIDATE}],
        'files': [
            {'filename': 'tests/test_new.py', 'status': 'added'},
            {'filename': 'app.py', 'status': 'modified'},
        ],
    }
    return responses


def test_approved_baseline_allows_new_tests_and_preserves_existing_ones(comparison):
    result = _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)
    assert result['baseline_sha'] == BASE_SHA and result['candidate_sha'] == CANDIDATE
    assert result['verification_scope'] == 'github_structural_test_integrity'
    assert result['new_test_files'] == ['tests/test_new.py']
    assert result['changed_file_count'] == 2


@pytest.mark.parametrize('change', [
    {'filename': 'test_persistence.py', 'status': 'modified'},
    {'filename': 'tests/browser_acceptance.py', 'status': 'removed'},
    {'filename': 'obsolete.py', 'previous_filename': 'test_legacy.py', 'status': 'renamed'},
    {'filename': '.github/workflows/pr-validation.yml', 'status': 'modified'},
    {'filename': '.github/actions/new/action.yml', 'status': 'added'},
    {'filename': 'pytest.ini', 'status': 'modified'},
    {'filename': 'requirements-browser.txt', 'status': 'modified'},
    {'filename': 'staging/fixtures/handlogger.json', 'status': 'modified'},
])
def test_existing_tests_and_controlled_paths_cannot_change(comparison, change):
    comparison[COMPARE]['files'].append(change)
    with pytest.raises(github.GitHubVerificationError, match='protected test, configuration, or CI'):
        _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)


def test_compare_requires_full_commit_page_and_nontruncated_files(comparison):
    comparison[COMPARE]['total_commits'] = 3
    with pytest.raises(github.GitHubVerificationError, match='complete response page'):
        _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)

    comparison[COMPARE]['total_commits'] = 1
    comparison[COMPARE]['files'] = [
        {'filename': f'docs/page{i}.md', 'status': 'modified'} for i in range(300)
    ]
    with pytest.raises(github.GitHubVerificationError, match='truncated or inconsistent'):
        _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)


def test_compare_rejects_diverged_history_or_wrong_target(comparison):
    comparison[COMPARE]['merge_base_commit']['sha'] = 'f' * 40
    with pytest.raises(github.GitHubVerificationError, match='not descended'):
        _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)
    comparison[COMPARE]['merge_base_commit']['sha'] = BASE_SHA
    comparison[COMPARE]['commits'] = [{'sha': 'f' * 40}]
    with pytest.raises(github.GitHubVerificationError, match='exact candidate'):
        _reader(comparison).verify_test_integrity(BASE_SHA, CANDIDATE)
