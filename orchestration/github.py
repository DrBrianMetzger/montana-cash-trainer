"""Read-only GitHub linkage and exact-head verification for MCT orchestration."""

from datetime import datetime, timezone
import json
import os
import re
from shutil import which
import subprocess
from tempfile import TemporaryDirectory


WORKFLOW = 'pr-validation.yml'
WORKFLOW_PATH = f'.github/workflows/{WORKFLOW}'
REQUIRED_CHECKS = (
    (
        'validation',
        (
            'Verify candidate SHA and Python syntax',
            'Collect tests',
            'Run unit and regression tests',
            'Run offline Streamlit smoke and acceptance tests',
            'Upload test results',
        ),
        'mct-test-results',
    ),
    (
        'Isolated browser acceptance',
        (
            'Verify candidate and initialize isolated browser home',
            'Run browser acceptance at desktop and mobile sizes',
            'Upload browser evidence',
        ),
        'mct-browser-evidence',
    ),
)


class GitHubError(RuntimeError):
    """GitHub observation failed without mutating the remote repository."""


class GitHubUnavailable(GitHubError):
    """The dedicated read credential or the GitHub request is unavailable."""


class GitHubVerificationError(GitHubError):
    """Provider evidence is absent, stale, failing, or inconsistent."""


def _gh_get(endpoint):
    token = os.environ.get('MCT_GITHUB_READ_TOKEN')
    if not token or not token.strip():
        raise GitHubUnavailable('Set MCT_GITHUB_READ_TOKEN to an approved GitHub read-only credential.')
    binary = which('gh')
    if not binary:
        raise GitHubUnavailable('Install the GitHub CLI to verify CI evidence.')
    # The operator supplies a scoped credential. Avoid ambient GitHub login,
    # account tokens, proxies and user config. Never log stderr or raw payloads.
    with TemporaryDirectory(prefix='mct-gh-') as config:
        environment = {
            'HOME': config,
            'GH_CONFIG_DIR': config,
            'GH_TOKEN': token,
            'GH_PROMPT_DISABLED': '1',
            'PATH': os.defpath,
        }
        try:
            result = subprocess.run(
                [binary, 'api', '--hostname', 'github.com', '--method', 'GET', endpoint],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8',
                env=environment, check=True, timeout=30,
            )
            return json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise GitHubUnavailable('GitHub read failed. Check read scope, repository access and connectivity.') from None


def _is_sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def _path_kind(path):
    if not isinstance(path, str) or any(part in ('', '.', '..') for part in path.split('/')):
        raise GitHubVerificationError('GitHub returned an invalid comparison path.')
    parts = path.split('/')
    name = parts[-1]
    if (parts[:2] in (['.github', 'workflows'], ['.github', 'actions'])
            or parts[0] == '.streamlit' or name in {
                'conftest.py', 'pytest.ini', '.pytest.ini', 'pyproject.toml', 'setup.py',
                'setup.cfg', 'tox.ini', 'noxfile.py', '.python-version', 'config.toml',
                'sitecustomize.py', 'usercustomize.py',
            }
            or name.startswith(('requirements', 'constraints')) and name.endswith(('.txt', '.in'))):
        return 'config'
    if ('tests' in parts[:-1] or parts[:2] == ['staging', 'fixtures'] or name == 'synthetic_fixture.json'
            or name.endswith('.py') and (name.startswith('test_') or name.endswith('_test.py'))):
        return 'test'
    return None


def _positive_int(value):
    return type(value) is int and value > 0


def _object(value):
    if not isinstance(value, dict):
        raise GitHubVerificationError('GitHub returned invalid verification metadata.')
    return value


def _objects(value):
    if not isinstance(value, list):
        raise GitHubVerificationError('GitHub returned invalid verification metadata.')
    return [_object(row) for row in value]


def _complete_page(payload, key, count_key='total_count'):
    rows = _objects(payload.get(key))
    count = payload.get(count_key)
    if type(count) is not int or not 0 <= count <= 100 or count != len(rows):
        raise GitHubVerificationError('GitHub evidence exceeds or does not match a complete response page.')
    return rows


def _one(records, label):
    if len(records) != 1:
        raise GitHubVerificationError(f'Missing or ambiguous {label} evidence.')
    return records[0]


def _stamp(value):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.utcoffset() is None:
            raise ValueError
    except (TypeError, ValueError):
        raise GitHubVerificationError('GitHub returned invalid evidence timestamps.') from None
    return parsed


def _now():
    return datetime.now(timezone.utc)


class GitHubReader:
    """Verify GitHub metadata and link immutable artifact IDs, without downloading archives."""

    def __init__(self, repository, request=None, *, now=None):
        if not isinstance(repository, str) or not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', repository):
            raise GitHubVerificationError('Repository must use GitHub owner/repository format.')
        if repository.rsplit('/', 1)[1] in {'.', '..'}:
            raise GitHubVerificationError('Repository must use GitHub owner/repository format.')
        self.repository = repository
        self._request = request if request is not None else _gh_get
        self._now = now if now is not None else _now
        self._web = f'https://github.com/{repository}'

    def _get(self, suffix):
        return _object(self._request(f'repos/{self.repository}/{suffix}'))

    def _pull_request(self, number):
        if not _positive_int(number):
            raise GitHubVerificationError('Pull request number must be a positive integer.')
        pr = self._get(f'pulls/{number}')
        if pr.get('number') != number or pr.get('state') != 'open' or pr.get('draft') is not True:
            raise GitHubVerificationError('Verification requires the linked open draft pull request.')
        head, base = _object(pr.get('head')), _object(pr.get('base'))
        for revision in (head, base):
            repo = _object(revision.get('repo')).get('full_name')
            if not isinstance(repo, str) or repo.casefold() != self.repository.casefold():
                raise GitHubVerificationError('Pull request must be in the authorized repository.')
        return {
            'number': number,
            'url': f'{self._web}/pull/{number}',
            'branch': head.get('ref'),
            'candidate_sha': head.get('sha'),
            'base_branch': base.get('ref'),
            'base_sha': base.get('sha'),
        }

    def read_assignment(self, issue_number, pull_request=None):
        """Observe an operator-selected issue and optional draft PR in the same repository."""
        if not _positive_int(issue_number):
            raise GitHubVerificationError('Issue number must be a positive integer.')
        issue = self._get(f'issues/{issue_number}')
        if issue.get('number') != issue_number or 'pull_request' in issue:
            raise GitHubVerificationError('The linked GitHub number is not an issue.')
        result = {
            'repository': self.repository,
            'issue': {
                'number': issue_number,
                'title': issue.get('title'),
                'state': issue.get('state'),
                'url': f'{self._web}/issues/{issue_number}',
            },
        }
        if pull_request is not None:
            result['pull_request'] = self._pull_request(pull_request)
        return result

    def verify_test_integrity(self, baseline_sha, candidate_sha):
        """Check that existing test and CI paths are untouched relative to the approved baseline."""
        if not _is_sha(baseline_sha) or not _is_sha(candidate_sha):
            raise GitHubVerificationError('Baseline and candidate must both use full lowercase Git SHAs.')
        compare = self._get(f'compare/{baseline_sha}...{candidate_sha}?per_page=100&page=1')
        if (
            _object(compare.get('base_commit')).get('sha') != baseline_sha
            or _object(compare.get('merge_base_commit')).get('sha') != baseline_sha
        ):
            raise GitHubVerificationError('Candidate is not descended from the approved test baseline.')
        commits = _complete_page(compare, 'commits', 'total_commits')
        expected_status = 'identical' if baseline_sha == candidate_sha else 'ahead'
        if (
            compare.get('status') != expected_status
            or expected_status == 'ahead' and (not commits or commits[-1].get('sha') != candidate_sha)
            or expected_status == 'identical' and commits
        ):
            raise GitHubVerificationError('Comparison does not identify the exact candidate.')
        files = _objects(compare.get('files'))
        if len(files) >= 300 or expected_status == 'identical' and files:
            raise GitHubVerificationError('Changed-file comparison may be truncated or inconsistent.')
        additions = []
        for change in files:
            status = change.get('status')
            name = change.get('filename')
            kind = _path_kind(name)
            if status not in ('added', 'removed', 'modified', 'renamed', 'copied', 'changed', 'unchanged'):
                raise GitHubVerificationError('GitHub returned an unknown file comparison status.')
            previous_kind = _path_kind(change.get('previous_filename')) if status in ('renamed', 'copied') else None
            if kind == 'test' and status == 'added':
                additions.append(name)
            elif kind or previous_kind:
                raise GitHubVerificationError('Candidate changes a protected test, configuration, or CI path.')
        return {
            'result': 'pass',
            'baseline_sha': baseline_sha,
            'candidate_sha': candidate_sha,
            'changed_file_count': len(files),
            'new_test_files': sorted(additions),
            'ref': f'{self._web}/compare/{baseline_sha}...{candidate_sha}',
            'verification_scope': 'github_structural_test_integrity',
        }

    def verify_candidate(self, pull_request, candidate_sha, expected_branch, expected_base='main'):
        """Check current draft head, exact-commit checks and available run artifacts."""
        if not _is_sha(candidate_sha):
            raise GitHubVerificationError('Candidate must be a full lowercase Git SHA.')
        if (not isinstance(expected_branch, str) or not expected_branch
                or not isinstance(expected_base, str) or not expected_base or expected_branch == expected_base):
            raise GitHubVerificationError('Verification requires an authorized feature branch and a distinct base.')
        pr = self._pull_request(pull_request)
        if (
            pr['candidate_sha'] != candidate_sha or pr['branch'] != expected_branch
            or pr['base_branch'] != expected_base
        ):
            raise GitHubVerificationError('Draft pull request head, candidate, or base does not match the assignment.')
        if not _is_sha(pr['base_sha']):
            raise GitHubVerificationError('Current draft PR base SHA is unavailable.')

        runs = self._get(
            f'actions/workflows/{WORKFLOW}/runs?head_sha={candidate_sha}&event=pull_request&per_page=100'
        )
        candidates = [
            run for run in _complete_page(runs, 'workflow_runs')
            if run.get('head_sha') == candidate_sha and run.get('head_branch') == expected_branch
            and run.get('event') == 'pull_request' and run.get('path') == WORKFLOW_PATH
            and any(link.get('number') == pull_request for link in _objects(run.get('pull_requests')))
        ]
        if not candidates or any(not _positive_int(run.get('id')) or not _positive_int(run.get('run_number'))
                                 for run in candidates):
            raise GitHubVerificationError('No identifiable pull-request validation run for this exact candidate.')
        run = max(candidates, key=lambda row: row['run_number'])
        if run.get('status') != 'completed' or run.get('conclusion') != 'success':
            raise GitHubVerificationError('The latest exact-candidate validation run has not passed.')
        link = _one([
            row for row in _objects(run.get('pull_requests')) if row.get('number') == pull_request
        ], 'current PR link')
        if (
            _object(link.get('head')).get('sha') != candidate_sha
            or _object(link.get('head')).get('ref') != expected_branch
            or _object(link.get('base')).get('sha') != pr['base_sha']
            or _object(link.get('base')).get('ref') != expected_base
        ):
            raise GitHubVerificationError('CI used a different PR head or base. Request current validation.')
        run_id, attempt = run['id'], run.get('run_attempt')
        if not _positive_int(attempt):
            raise GitHubVerificationError('CI attempt identifier is unavailable.')

        jobs = _complete_page(self._get(f'actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100'), 'jobs')
        artifacts = _complete_page(self._get(f'actions/runs/{run_id}/artifacts?per_page=100'), 'artifacts')
        run_url = f'{self._web}/actions/runs/{run_id}'
        observed = self._now()
        checks = [
            self._verify_check(jobs, artifacts, label, steps, name, pr, run_id, attempt, run_url, observed)
            for label, steps, name in REQUIRED_CHECKS
        ]
        if self._pull_request(pull_request) != pr:
            raise GitHubVerificationError('Pull request changed while CI evidence was being checked.')
        return {
            'kind': 'ci',
            'ref': run_url,
            'result': 'pass',
            'repository': self.repository,
            'pull_request': pr,
            'candidate_sha': candidate_sha,
            'run': {'id': run_id, 'attempt': attempt, 'url': run_url, 'workflow_path': WORKFLOW_PATH},
            'checks': checks,
            'observed_at': observed.isoformat(),
            'verification_scope': 'github_job_and_artifact_metadata',
        }

    @staticmethod
    def _verify_check(jobs, artifacts, label, required_steps, artifact_name, pr, run_id, attempt, run_url, observed):
        job = _one([row for row in jobs if row.get('name') == label], label)
        if (
            job.get('run_id') != run_id or job.get('run_attempt') != attempt
            or job.get('head_sha') != pr['candidate_sha'] or job.get('status') != 'completed'
            or job.get('conclusion') != 'success' or not _positive_int(job.get('id'))
        ):
            raise GitHubVerificationError(f'{label} did not pass for the candidate and run attempt.')
        steps = _objects(job.get('steps'))
        for name in required_steps:
            step = _one([row for row in steps if row.get('name') == name], name)
            if step.get('status') != 'completed' or step.get('conclusion') != 'success':
                raise GitHubVerificationError(f'{name} did not complete successfully.')
        started, completed = _stamp(job.get('started_at')), _stamp(job.get('completed_at'))
        artifact = _one([row for row in artifacts if row.get('name') == artifact_name], artifact_name)
        artifact_run = _object(artifact.get('workflow_run'))
        created, expires = _stamp(artifact.get('created_at')), _stamp(artifact.get('expires_at'))
        if (
            artifact.get('expired') is not False or not _positive_int(artifact.get('id'))
            or not _positive_int(artifact.get('size_in_bytes'))
            or artifact_run.get('id') != run_id or artifact_run.get('head_sha') != pr['candidate_sha']
            or artifact_run.get('head_branch') != pr['branch']
            or not started <= created <= completed <= observed or expires <= observed
        ):
            raise GitHubVerificationError(f'{artifact_name} is expired or does not match the successful job attempt.')
        digest = artifact.get('digest')
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest)):
            raise GitHubVerificationError(f'{artifact_name} has invalid digest metadata.')
        return {
            'name': label,
            'job_id': job['id'],
            'job_url': f"{run_url}/job/{job['id']}",
            'conclusion': 'success',
            'artifact': {
                'id': artifact['id'],
                'name': artifact_name,
                'url': f"{run_url}/artifacts/{artifact['id']}",
                'size_in_bytes': artifact['size_in_bytes'],
                'digest': digest,
                'expires_at': artifact['expires_at'],
            },
        }
