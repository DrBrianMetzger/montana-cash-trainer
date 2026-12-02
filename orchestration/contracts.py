"""Versioned role output and evidence contracts for MCT orchestration."""

import re
from urllib.parse import urlsplit

CONTRACT_VERSION = 1
ROLES = (
    'product_architect',
    'software_engineer',
    'qa_engineer',
    'integration_engineer',
    'release_manager',
)
OPTIONAL_GATES = ('sensitive_data', 'database_schema', 'paid_spend', 'scope_change')


class WorkflowError(ValueError):
    """A safe error for an invalid contract or workflow operation."""


def text(value, field, *, limit=8000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise WorkflowError(f'{field} must be nonempty text of up to {limit} characters')
    return value.strip()


def revision(value, *, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{40}', value):
        raise WorkflowError('Candidate revision must be a full lowercase 40-character commit SHA')
    return value


def _objects(values, field, maximum=100):
    if not isinstance(values, list) or len(values) > maximum:
        raise WorkflowError(f'{field} must be a list of at most {maximum} entries')
    return values


def evidence_item(item, candidate, *, required_kind=None):
    if not isinstance(item, dict):
        raise WorkflowError('Evidence must be an object')
    kind = text(item.get('kind'), 'Evidence kind', limit=60)
    if required_kind is not None and kind != required_kind:
        raise WorkflowError(f'Expected {required_kind} evidence')
    ref = text(item.get('ref'), 'Evidence reference', limit=1500)
    try:
        url = urlsplit(ref)
    except ValueError:
        raise WorkflowError('Invalid evidence reference') from None
    if url.username is not None or url.password is not None or url.query:
        raise WorkflowError('Evidence references must omit credentials and query strings')
    if any(character.isspace() or ord(character) < 32 for character in ref):
        raise WorkflowError('Evidence references must omit whitespace and control characters')
    if 'candidate_sha' not in item or item['candidate_sha'] != candidate:
        raise WorkflowError('Evidence candidate SHA does not match the role output')
    canonical = {'kind': kind, 'ref': ref, 'candidate_sha': candidate}
    if 'result' in item:
        if item['result'] not in ('pass', 'fail', 'pending'):
            raise WorkflowError('Invalid evidence result')
        canonical['result'] = item['result']
    if 'sha256' in item:
        digest = item['sha256']
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise WorkflowError('Evidence digest must be a full SHA-256 hash')
        canonical['sha256'] = digest
    return canonical


def _criteria(values):
    entries = []
    seen = set()
    for item in _objects(values, 'Acceptance criteria', maximum=50):
        if not isinstance(item, dict):
            raise WorkflowError('Acceptance criteria must be objects')
        criterion = text(item.get('id'), 'Criterion ID', limit=60)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', criterion) or criterion in seen:
            raise WorkflowError('Acceptance criteria IDs must be unique identifiers')
        seen.add(criterion)
        entries.append({'id': criterion, 'description': text(item.get('description'), 'Criterion description')})
    if not entries:
        raise WorkflowError('At least one acceptance criterion is required')
    return entries


def _qa_details(details, approved, result):
    criteria = {item['id'] for item in approved}
    results = details.get('criteria_results')
    if (not isinstance(results, dict) or set(results) != criteria
            or any(status not in ('pass', 'fail') for status in results.values())):
        raise WorkflowError('QA must evaluate every approved criterion exactly once')
    failed = {criterion for criterion, status in results.items() if status == 'fail'}
    if (result == 'fail') != bool(failed):
        raise WorkflowError('QA result must agree with criterion results')

    defects = []
    for defect in _objects(details.get('defects', []), 'QA defects'):
        if not isinstance(defect, dict) or not isinstance(defect.get('criterion_id'), str):
            raise WorkflowError('A defect must identify its failed criterion')
        criterion = defect['criterion_id']
        if criterion not in failed:
            raise WorkflowError('A defect must identify its failed criterion')
        defects.append({
            'criterion_id': criterion,
            'expected': text(defect.get('expected'), 'Expected behavior'),
            'actual': text(defect.get('actual'), 'Actual behavior'),
            'reproduce': text(defect.get('reproduce'), 'Reproduction steps'),
        })
    if {defect['criterion_id'] for defect in defects} != failed:
        raise WorkflowError('Every failed criterion needs a reproducible defect')
    return {'criteria_results': dict(results), 'defects': defects}


def validate_output(output, assignment_id, role, candidate, approved_criteria, criteria_digest=None):
    if not isinstance(output, dict):
        raise WorkflowError('Role output must be an object')
    fields = {'assignment_id', 'role', 'candidate_sha', 'work_performed', 'evidence',
              'result', 'next_action', 'blockers'}
    if not fields <= output.keys() or output.keys() - fields - {'details', 'contract_version', 'criteria_digest'}:
        raise WorkflowError('Role output fields do not match the documented contract')
    version = output.get('contract_version', CONTRACT_VERSION)
    if type(version) is not int or version != CONTRACT_VERSION:
        raise WorkflowError('Unsupported role contract version')
    if output['assignment_id'] != assignment_id or output['role'] != role or role not in ROLES:
        raise WorkflowError('Role output does not match the leased assignment and role')
    if output.get('criteria_digest', criteria_digest) != criteria_digest:
        raise WorkflowError('Role output criteria digest does not match the leased criteria')

    new_candidate = revision(output['candidate_sha'], optional=role == 'product_architect'
                             or (role == 'software_engineer' and output['result'] != 'pass'))
    if role != 'software_engineer' and new_candidate != candidate:
        raise WorkflowError('Role output candidate SHA does not match the active candidate')
    result = output['result']
    if result not in ('pass', 'fail', 'blocked'):
        raise WorkflowError('Role result must be pass, fail or blocked')
    details = output.get('details', {})
    if not isinstance(details, dict):
        raise WorkflowError('Role details must be an object')
    blockers = [text(item, 'Blocker') for item in _objects(output['blockers'], 'Blockers')]
    if result == 'blocked' and not blockers:
        raise WorkflowError('A blocked role output needs an actionable blocker')
    if result == 'pass' and blockers:
        raise WorkflowError('A passing role output cannot contain unresolved blockers')
    if role == 'product_architect' and result == 'pass':
        if 'criteria' not in details or details.keys() - {'criteria', 'required_gates'}:
            raise WorkflowError('Product output requires numbered criteria')
        gates = _objects(details.get('required_gates', []), 'Proposed approval gates', maximum=len(OPTIONAL_GATES))
        if any(gate not in OPTIONAL_GATES for gate in gates):
            raise WorkflowError('Product can only request supported human approval gates')
        details = {'criteria': _criteria(details['criteria']), 'required_gates': sorted(set(gates))}
    elif role == 'qa_engineer' and result != 'blocked':
        if details.keys() - {'criteria_results', 'defects'}:
            raise WorkflowError('QA can report defects but cannot change criteria')
        details = _qa_details(details, approved_criteria, result)
    elif details:
        raise WorkflowError('Unexpected role details. Approved criteria and scope cannot be changed by a role output.')

    evidence = [evidence_item(item, new_candidate) for item in _objects(output['evidence'], 'Evidence')]
    if role in ('qa_engineer', 'integration_engineer', 'release_manager') and result != 'blocked' and not evidence:
        raise WorkflowError('This role result requires candidate-bound evidence')
    return {
        'contract_version': CONTRACT_VERSION, 'assignment_id': assignment_id, 'role': role,
        'candidate_sha': new_candidate, 'criteria_digest': criteria_digest,
        'work_performed': text(output['work_performed'], 'Work performed'),
        'evidence': evidence, 'result': result, 'next_action': text(output['next_action'], 'Next action'),
        'blockers': blockers, 'details': details,
    }
