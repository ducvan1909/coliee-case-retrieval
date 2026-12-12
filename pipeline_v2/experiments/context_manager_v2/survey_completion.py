"""Canonical survey-integrity readiness and closure-attested deferred projection."""
from copy import deepcopy
from . import source_gate, survey_policy

VERSION = 'cm4-survey-integrity-v1'
POLICY = {
    'version': VERSION,
    'closure_requirement': 'full_assessed',
    'progress_model': 'survey_work_v1',
    'blocked_behavior': 'pause_with_evidence',
}


def validate_policy(value):
    if value is None:
        return None
    if not isinstance(value, dict) or value != POLICY:
        raise ValueError('Invalid survey integrity policy')
    return deepcopy(value)


def enabled(context):
    return bool((context.get('survey') or {}).get('integrity_policy'))


def assessment_context(context):
    """Project closure-attested deferred searches as assessed without mutating status."""
    result = deepcopy(context)
    survey = result.get('survey') or {}
    if survey.get('phase') != 'retrieval':
        return result
    closure = survey_policy.current_closure(result)
    if closure is None:
        return result
    digest = survey.get('integrity_source_hash')
    for key, row in result.get('source_gate', {}).items():
        if (row.get('status') != 'search_deferred'
                or row.get('decision') != 'search_needed'):
            continue
        if digest is not None and row.get('source_hash') != digest:
            continue
        entry = closure.get('permits', {}).get(key)
        if (entry and entry.get('decision_fingerprint') == survey_policy.decision_identity(row)
                and entry.get('query_text') == source_gate.query_text(row)
                and (digest is None or entry.get('decision', {}).get('source_hash') == digest)):
            row['status'] = 'approved'
    return result


def _row_spans(row):
    settled = row.get('settled_spans')
    if isinstance(settled, list) and settled:
        return [list(s) for s in settled if isinstance(s, (list, tuple)) and len(s) == 2]
    prop = row.get('proposition')
    if isinstance(prop, dict) and isinstance(prop.get('span_bytes'), list) and len(prop['span_bytes']) == 2:
        return [list(prop['span_bytes'])]
    span = row.get('visible_span_bytes')
    if isinstance(span, list) and len(span) == 2:
        return [list(span)]
    return []


def readiness(context, paragraphs=None, digest=None):
    """Pure snapshot from accepted decisions and paragraph domain; never uses exposure."""
    projected = assessment_context(context)
    survey = projected.get('survey') or {}
    domain_rows = paragraphs if paragraphs is not None else survey.get('integrity_domain') or []
    source_hash = digest if digest is not None else survey.get('integrity_source_hash')
    domain = survey_policy.union([list(row['span_bytes']) for row in domain_rows if row.get('span_bytes')])
    accepted = []
    unresolved_context = []
    drafts = []
    deferred_source = []
    for key, row in sorted(projected.get('source_gate', {}).items()):
        if source_hash is not None and row.get('source_hash') != source_hash:
            continue
        status = row.get('status')
        if status in ('superseded', 'replaced', 'retired'):
            continue
        spans = _row_spans(row)
        if status in ('approved', 'screened', 'searched', 'grouped') and row.get('decision') in ('search_needed', 'no_search_needed'):
            accepted.extend(spans)
        elif status == 'context_unavailable':
            continue
        elif status in ('unresolved', 'needs_more_context') or row.get('context_request'):
            unresolved_context.append({'need_id': key, 'span_bytes': spans[0] if spans else None})
        elif status in ('draft', 'pending'):
            drafts.append({'need_id': key, 'span_bytes': spans[0] if spans else None})
        elif status in ('deferred', 'search_deferred'):
            deferred_source.append({'need_id': key, 'span_bytes': spans[0] if spans else None, 'status': status})
    for key, draft in sorted((projected.get('anchor_drafts') or {}).items()):
        if isinstance(draft, dict) and draft.get('status') != 'closed':
            drafts.append({'draft_id': key, 'span_bytes': draft.get('scope')})
    accepted_union = survey_policy.union(accepted)
    assessed = survey_policy.union([
        piece for region in accepted_union for piece in survey_policy.intersection(domain, region)
    ]) if domain else accepted_union
    unassessed = survey_policy.subtract(domain, assessed) if domain else []
    total_bytes = sum(b - a for a, b in domain)
    assessed_bytes = sum(b - a for a, b in assessed)
    unassessed_bytes = sum(b - a for a, b in unassessed)
    blockers = {
        'unassessed_spans': unassessed,
        'unresolved_context': unresolved_context,
        'drafts': drafts,
        'deferred_source': deferred_source,
    }
    from .source_unavailable import spans
    unavailable = survey_policy.union(spans(context, source_hash))
    pending = survey_policy.subtract(unassessed, unavailable)
    ready = bool(domain) and not (pending or unresolved_context or drafts or deferred_source)
    return {
        'version': VERSION,
        'ready': ready,
        'source_hash': source_hash,
        'total_bytes': total_bytes,
        'assessed_bytes': assessed_bytes,
        'unassessed_bytes': unassessed_bytes,
        'domain_spans': domain,
        'assessed_spans': assessed,
        'unassessed_spans': unassessed,
        'unavailable_context_spans': unavailable,
        'pending_spans': pending,
        'blockers': blockers,
    }


def snapshot(engine, context):
    paragraphs = getattr(engine.harness, 'query_paragraphs', None)
    digest = getattr(engine.harness.identity, 'query_source_hash', None)
    return readiness(context, paragraphs=paragraphs, digest=digest)


def deferred_outcome_proof(engine, context, state, final):
    """Return True iff terminal partial result is solely due to closure-attested deferred searches."""
    survey = context.get('survey') or {}
    if survey.get('phase') != 'retrieval':
        return False
    closure = survey_policy.current_closure(context)
    if closure is None:
        return False
    digest = engine.harness.identity.query_source_hash
    deferred_keys = [
        key for key, row in context.get('source_gate', {}).items()
        if row.get('status') == 'search_deferred' and row.get('decision') == 'search_needed'
        and row.get('source_hash') == digest
    ]
    if not deferred_keys:
        return False
    for key in deferred_keys:
        row = context['source_gate'][key]
        entry = closure.get('permits', {}).get(key)
        if not (entry and entry.get('decision_fingerprint') == survey_policy.decision_identity(row)
                and entry.get('query_text') == source_gate.query_text(row)
                and entry.get('decision', {}).get('source_hash') == digest):
            return False
    snap = snapshot(engine, context)
    if not snap['ready']:
        return False
    consumed = set(survey.get('consumed_permits') or survey.get('consumed') or {})
    unprocessed_approved = [
        key for key, row in context.get('source_gate', {}).items()
        if row.get('status') == 'approved' and row.get('decision') == 'search_needed'
        and key not in consumed
    ]
    if unprocessed_approved:
        return False
    if state.in_flight or state.pending_action or state.active_action or state.pending_assessments:
        return False
    if final.get('stop_reason') == 'failure' or final.get('fallback'):
        return False
    return True


def unavailable_outcome_proof(engine, context, state, final):
    from .source_unavailable import spans
    digest = engine.harness.identity.query_source_hash
    if not spans(context, digest) or not snapshot(engine, context)['ready']:
        return False
    closure = survey_policy.current_closure(context)
    if closure is None or context['survey']['phase'] != 'retrieval':
        return False
    active = (state.active_action or {}).get('action', {})
    completing = (active.get('action') == 'finish_case_review'
                  or active.get('action') == 'stop' and active.get('args', {}).get('reason') == 'complete')
    if (state.in_flight or state.pending_action or state.pending_assessments
            or active and not completing):
        return False
    consumed = set(context['survey'].get('consumed_permits', {}))
    if any(row.get('status') == 'approved' and row.get('decision') == 'search_needed'
           and key not in consumed for key, row in context.get('source_gate', {}).items()):
        return False
    if final.get('unfinished_search_query_count') or final.get('pending_candidate_pair_count'):
        return False
    events = engine._events()
    starts = {row['action_id']: row for row in events if row['kind'] == 'action_started'}
    successes = {row['action_id'] for row in events
                 if row['kind'] == 'action_result' and row.get('status') == 'success'}
    for proof in context['survey'].get('unavailable_context', []):
        start = starts.get(proof.get('action_id'), {})
        action = start.get('action', {})
        if (proof.get('action_id') not in successes
                or action.get('action') != 'source_context_unavailable'
                or action.get('args', {}).get('request_id') != proof['request_id']
                or action.get('args', {}).get('reason', '').strip() != proof['reason']):
            return False
    return not final.get('fallback') and final.get('stop_reason') != 'failure'
