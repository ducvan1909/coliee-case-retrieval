"""Permission-bound read suggestions from declared observations, never verdicts."""
from .contracts import VERSION, BINDING, SIGNALS, binding, span, strict


def _remaining(target, covered):
    pieces = [target]
    for low, high in covered:
        pieces = [[a, b] for start, end in pieces for a, b in (
            (start, min(end, low)), (max(start, high), end)) if a < b]
    return pieces


def analyze_quality(episode):
    strict(episode, ('version', *BINDING, 'evidence', 'permissions'), ('version', *BINDING, 'evidence', 'permissions'))
    ids = binding(episode)
    if not isinstance(episode['evidence'], list) or not isinstance(episode['permissions'], list):
        raise ValueError('Evidence and permissions must be arrays')
    permissions = {}
    for grant in episode['permissions']:
        grant_fields = ('id', 'role', 'case_id', 'source_hash', 'actions', 'span_bytes', 'episode_id', 'need_id', 'provenance')
        strict(grant, grant_fields, grant_fields)
        if (not isinstance(grant['id'], str) or not grant['id'] or grant['id'] in permissions or grant['role'] not in ('query_case', 'candidate_case')
                or not span(grant['span_bytes']) or not isinstance(grant['actions'], list)
                or any(v not in ('read_source',) for v in grant['actions'])
                or grant['provenance'] not in ('SIMULATED', 'LOG_OBSERVED')
                or not all(isinstance(grant[k], str) and grant[k] for k in ('case_id', 'episode_id', 'need_id'))
                or not isinstance(grant['source_hash'], str) or len(grant['source_hash']) != 64
                or any(c not in '0123456789abcdef' for c in grant['source_hash'])):
            raise ValueError('Invalid read permission')
        permissions[grant['id']] = grant
    suggestions, warnings, seen = [], [], []
    redundant = 0
    for observation in episode['evidence']:
        provenance = ('case_id', 'source_hash', 'span_bytes')
        strict(observation, ('ref', 'role', 'subject', 'status', 'signal', 'target_span', 'covered_spans', 'permission_id', *provenance),
               ('ref', 'role', 'subject', 'status', 'signal', *provenance))
        if (not isinstance(observation['ref'], str) or not observation['ref']
                or observation['role'] not in ('query_case', 'candidate_case')
                or not isinstance(observation['subject'], str) or not observation['subject']
                or observation['status'] not in ('missing', 'conflicting', 'verified', 'suppressed', 'unknown')
                or observation['signal'] not in SIGNALS or not span(observation['span_bytes'])
                or observation['case_id'] != ids[observation['role'] + '_id']
                or not isinstance(observation['source_hash'], str) or len(observation['source_hash']) != 64
                or any(c not in '0123456789abcdef' for c in observation['source_hash'])):
            raise ValueError('Invalid evidence observation')
        covered = observation.get('covered_spans', [])
        if not isinstance(covered, list) or any(not span(v) for v in covered):
            raise ValueError('Invalid covered spans')
        target = observation.get('target_span')
        if target is not None and not span(target): raise ValueError('Invalid target span')
        warning = {key: observation[key] for key in ('ref', 'role', 'subject', 'status', 'signal', *provenance)}
        warning.update(reason='CHECK_SUBJECT_AND_CONTEXT', action='NO_READ_REQUIRED')
        if observation['status'] == 'verified':
            warnings.append(warning)
            continue
        if observation['signal'] == 'near_duplicate_id':
            warning['reason'] = 'KEEP_OFFICIAL_CASE_IDS_DISTINCT'
        elif observation['signal'] == 'adopted_quote':
            warning['reason'] = 'CHECK_PRESENT_COURT_ADOPTION_WITHOUT_REJECTING_QUOTATION'
        if target is None:
            warning['action'] = 'UNRESOLVED_TARGET'
            warnings.append(warning)
            continue
        grant = permissions.get(observation.get('permission_id'))
        case_id = ids[observation['role'] + '_id']
        if (not grant or grant['role'] != observation['role'] or grant['case_id'] != case_id
                or grant['episode_id'] != ids['episode_id'] or grant['need_id'] != ids['need_id']
                or grant['source_hash'] != observation['source_hash']
                or 'read_source' not in grant['actions'] or grant['span_bytes'][0] > target[0]
                or grant['span_bytes'][1] < target[1]):
            warning['action'] = 'MISSING_PERMISSION'
            warnings.append(warning)
            continue
        prior = covered + [s for role, case, digest, s in seen if role == observation['role'] and case == case_id and digest == observation['source_hash']]
        pieces = _remaining(target, prior)
        if not pieces:
            redundant += 1
            warning['action'] = 'ALREADY_COVERED'
        else:
            warning['action'] = 'TARGETED_READ_SUGGESTED'
            for piece in pieces:
                suggestions.append(dict(evidence_ref=observation['ref'], role=observation['role'],
                    case_id=case_id, subject=observation['subject'], status=observation['status'],
                    reason=warning['reason'], permission_id=grant['id'], action='read_source', expected_new_span=piece))
                seen.append((observation['role'], case_id, observation['source_hash'], piece))
        warnings.append(warning)
    return dict(version=VERSION, analysis='quality_advisory', classification='OFFLINE_DECLARED_OBSERVATIONS', **ids,
        warnings=warnings, suggested_reads=suggestions, expected_new_spans=[v['expected_new_span'] for v in suggestions],
        redundant_read_proposals=redundant, verdict='NOT_PRODUCED', historical_tp_risk='UNKNOWN_WITHOUT_SEPARATE_EVALUATION',
        runtime_authority=False)
