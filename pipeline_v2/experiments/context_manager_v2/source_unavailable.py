"""Evidence-bound unresolved source context, separate from assessed coverage."""
from copy import deepcopy
from pipeline_v2.agent_harness.contracts import HarnessError


def spans(context, digest):
    requests = {row['request_id']: row for row in context.get('survey', {}).get('context_requests', [])}
    result = []
    for row in context.get('survey', {}).get('unavailable_context', []):
        request = requests.get(row.get('request_id'), {})
        parent = context.get('source_gate', {}).get(row.get('source_need_ref'), {})
        if (row.get('source_hash') == digest and row.get('action_id') and row.get('evidence_refs')
                and request.get('status') == 'unavailable' and parent.get('status') == 'context_unavailable'
                and row.get('evidence_binding') == request.get('evidence_binding')
                and row.get('span_bytes') == request.get('target_span')
                and row.get('neighbor_spans') == request.get('neighbor_spans')
                and row.get('reason') == request.get('resolution_reason')):
            result.append(row['span_bytes'])
    return result


def offered(engine, context, payload):
    from . import survey_policy
    rows = payload.get('excerpts', [])
    result = []
    for request in context.get('survey', {}).get('context_requests', []):
        if request['status'] != 'blocked' or 'neighbor_spans' not in request:
            continue
        wanted = [request['target_span'], *request['neighbor_spans']]
        delivered = [row['span_bytes'] for row in rows
                     if row['case_id'] == engine.harness.identity.query_id
                     and row['source_hash'] == request['source_hash']]
        if all(not survey_policy.subtract([span], delivered) for span in wanted):
            result.append(request['request_id'])
    return result


def commit(engine, context, manifest, args, action_id):
    payload = {'excerpts': manifest['excerpts']}
    frozen = manifest['context']
    if args['request_id'] not in offered(engine, frozen, payload):
        raise HarnessError('Unavailable source context requires the current primary and neighbor evidence')
    frozen_request = next(row for row in frozen['survey']['context_requests']
                          if row['request_id'] == args['request_id'])
    current_request = next((row for row in context['survey']['context_requests']
                            if row['request_id'] == args['request_id']), None)
    if current_request != frozen_request:
        raise HarnessError('Unavailable source context request changed after admission')
    reason = args['reason']
    if not isinstance(reason, str) or not 4 <= len(reason.strip()) <= 240:
        raise HarnessError('Unavailable source context requires an explicit reason')
    request = next(row for row in context['survey']['context_requests']
                   if row['request_id'] == args['request_id'] and row['status'] == 'blocked')
    row = context['source_gate'][request['source_need_ref']]
    if row['source_hash'] != engine.harness.identity.query_source_hash:
        raise HarnessError('Unavailable source context source differs')
    refs = [item['ref'] for item in manifest['excerpts']
            if item['case_id'] == engine.harness.identity.query_id]
    context['survey'].setdefault('unavailable_context', []).append({
        'request_id': request['request_id'], 'source_need_ref': request['source_need_ref'],
        'evidence_binding': request['evidence_binding'],
        'source_hash': request['source_hash'], 'span_bytes': list(request['target_span']),
        'neighbor_spans': deepcopy(request['neighbor_spans']), 'evidence_refs': refs,
        'reason': reason.strip(), 'action_id': action_id})
    request.update(status='unavailable', resolution_reason=reason.strip())
    row.update(status='context_unavailable', unavailable_reason=reason.strip())
