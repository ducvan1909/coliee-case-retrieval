"""Action contract bound to refreshed, source-specific pending evidence work.

Integrated directly into passage_review / Engine / LoopGuard:
- Filters pending read menus to missing same-source bytes and deduplicates
  aliases pointing to identical byte spans.
- Provides explicit `release_requested_evidence` action with a required reason,
  keeping the active candidate open.
- Hides `request_identity_check` and `conclude_candidate` while pending
  evidence requests remain unresolved.
- Detects confirmed model schema rejections so the runtime pauses nonterminally
  across restarts instead of closing terminal.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pipeline_v2.agent_harness.contracts import fingerprint

from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import HarnessError, WorkflowPaused
from pipeline_v2.agent_harness.evidence import normalize_result
from . import evidence_packet, passage_review

VERSION = 'cm4-action-contract-v1'
RELEASE = 'release_requested_evidence'
READS = {
    'read_query_citation_context',
    'read_passage_attribution',
    'read_candidate_identity',
    'revisit_case_passage',
    'read_case_passages',
    'continue_raw_evidence',
}
FINALIZE = {'conclude_candidate', 'request_identity_check'}


def rejected_model_schema(receipt):
    return bool(
        receipt
        and receipt.get('received_response') is True
        and receipt.get('status') == 'malformed'
        and not receipt.get('telemetry_error')
        and receipt.get('schema_validation') == 'rejected'
        and receipt.get('error') in (
            'response_rejected:ValidationError',
            'scripted_rejected:ValidationError',
            'response_rejected:JSONDecodeError',
            'scripted_rejected:JSONDecodeError',
            'response_rejected:ResponseSchemaError',
            'scripted_rejected:ResponseSchemaError',
        )
    )


def pending_requests(engine, context, query):
    local = context.get('passage_session', {})
    if not local.get('candidate_id') or not getattr(engine, 'identity_check_enabled', False):
        return []
    value = evidence_packet.draft(engine, local, query, local['candidate_id'])
    evidence_packet.refresh(value, lambda case, digest: passage_review.delivered(engine, case, digest))
    return [row for row in value['read_requests'] if row['status'] == 'pending']


def intersects_pending(target, pending, engine):
    span = target.get('span_bytes')
    if span is None:
        return False
    for row in pending:
        if (target.get('case_id'), target.get('source_hash')) != (row['case_id'], row['source_hash']):
            continue
        gaps = evidence_packet.gaps(
            row['requested_span'],
            passage_review.delivered(engine, row['case_id'], row['source_hash']),
        )
        if any(span[0] < right and left < span[1] for left, right in gaps):
            return True
    return False


def _remove_inline_release(parameters):
    parameters.get('properties', {}).pop('release_requests', None)
    if 'required' in parameters:
        parameters['required'] = [key for key in parameters['required'] if key != 'release_requests']
    for composition in ('anyOf', 'oneOf', 'allOf'):
        for branch in parameters.get(composition, []):
            _remove_inline_release(branch)


def project(engine, context, query, compiled, *, visible_keys=()):
    payload, schema, handles, rows = deepcopy(compiled)
    pending = pending_requests(engine, context, query)
    pending = [row for row in pending if row['request_key'] not in visible_keys]
    keys = [row['request_key'] for row in pending]
    tools, branches = [], []
    for tool, branch in zip(payload['available_tools'], schema['anyOf']):
        name = tool['name']
        if pending and name in FINALIZE:
            continue
        parameters = tool['parameters']
        props = parameters['properties']
        # Release is a separate action with one stable pending key.
        _remove_inline_release(parameters)
        if pending and name in READS:
            field = next((key for key in ('target_ref', 'passage_ref') if key in props), None)
            if field is None:
                continue
            choices = [
                ref for ref in props[field].get('enum', [])
                if intersects_pending(handles.get(ref, {}), pending, engine)
            ]
            # Different aliases of the same bytes must not offer fake progress.
            unique, seen = [], set()
            for ref in choices:
                target = handles[ref]
                identity = (target['case_id'], target['source_hash'], tuple(target['span_bytes']))
                if identity not in seen:
                    unique.append(ref)
                    seen.add(identity)
            if not unique:
                continue
            props[field]['enum'] = unique
        branch['properties']['args'] = deepcopy(parameters)
        tools.append(tool)
        branches.append(branch)
    if pending:
        parameters = {
            'type': 'object',
            'properties': {
                'request_key': {'type': 'string', 'enum': keys},
                'reason': {
                    'type': 'string',
                    'minLength': 4,
                    'maxLength': 160,
                    'pattern': r'^\S[\s\S]{2,}\S$',
                },
            },
            'required': ['request_key', 'reason'],
            'additionalProperties': False,
        }
        tools.append({
            'name': RELEASE,
            'parameters': parameters,
            'description': 'Explicitly release one pending evidence scope with your reason; keep this candidate case open.',
        })
        branch = engine._branch(RELEASE, parameters['properties'])
        branch['properties']['args'] = deepcopy(parameters)
        branches.append(branch)
        payload.setdefault('m6', {})['requested_evidence'] = deepcopy(pending)
        payload['last_action_feedback']['guidance'] = (
            'Read the missing bytes of a pending evidence scope or explicitly release that scope with a reason. '
            'Candidate case conclusion and identity check become available after all pending scopes are resolved.'
        )
    if not pending:
        payload.get('m6', {}).pop('requested_evidence', None)
    if not branches:
        raise WorkflowPaused('PAUSED', 'action_contract:no_admissible_action')
    payload['available_tools'] = tools
    payload['last_action_feedback']['next_options'] = [tool['name'] for tool in tools]
    schema['anyOf'] = branches
    return payload, schema, handles, rows


def release(engine, db, state, context, query, action, action_id, manifest=None):
    local = context['passage_session']
    value = evidence_packet.draft(engine, local, query, local['candidate_id'])
    evidence_packet.refresh(value, lambda case, digest: passage_review.delivered(engine, case, digest))
    args = action['args']
    keys = {row['request_key'] for row in value['read_requests'] if row['status'] == 'pending'}
    received_during_request = False
    if args['request_key'] not in keys:
        frozen = (manifest or {}).get('context', {}).get('passage_session', {}).get('review_evidence', {})
        old = next(
            (row for row in frozen.get('read_requests', [])
             if row['request_key'] == args['request_key'] and row['status'] == 'pending'),
            None,
        )
        current = next((row for row in value['read_requests'] if row['request_key'] == args['request_key']), None)
        identity = ('request_key', 'case_id', 'source_hash', 'requested_span', 'role')
        received_during_request = bool(
            old and current and current['status'] == 'received'
            and all(old[key] == current[key] for key in identity)
        )
        if not received_during_request:
            raise HarnessError('Evidence release requires a current pending request key')
    if not received_during_request:
        evidence_packet.release(value, [args])
    local['review_evidence'] = value
    context['revision'] += 1
    result = normalize_result(
        ToolResult(
            {},
            source_requests=tuple(
                {'case_id': hit['case_id'], 'source_hash': hit['source_hash']} for hit in query['hits']
            ),
        ),
        state,
    )
    engine.harness._write(
        db,
        state,
        'action_result',
        action_id=action_id,
        status='success',
        result=result,
        reason=None,
        reload_refs=[],
        invalidated_assessments=[],
        assessments=[],
        pending_assessments=[],
        final=None,
        local_elapsed_ms=0,
        cm_context=context,
    )


def visible_refs(wire, rows, aliases):
    """Only complete literal records surviving final rendering prove delivery.

    Wire hashes are intentionally omitted by model_view; resolve the issued ref
    to the verified canonical source, then compare case, bytes and literal text.
    Truncated records conservatively prove no delivery of their canonical ref.
    """
    from .model_view import expand_candidate_text
    wire = expand_candidate_text(wire, rows, aliases)
    if wire is None:
        return []
    records = {row['ref']: row for row in rows}
    found = set()
    for item in wire.get('excerpts', []):
        ref = aliases.get(item.get('ref'), item.get('ref'))
        row = records.get(ref)
        if row is None:
            continue
        span = item.get('span_bytes')
        if (item.get('case_id') == row['case_id']
                and item.get('source_hash', row['source_hash']) == row['source_hash']
                and isinstance(span, (list, tuple)) and len(span) == 2
                and all(type(offset) is int for offset in span)
                and list(span) == list(row['span_bytes']) and item.get('text') == row['text']
                and isinstance(item.get('text'), str)
                and len(item['text'].encode('utf-8')) == span[1] - span[0]):
            found.add(ref)
    return [row['ref'] for row in rows if row['ref'] in found]


def visibility(engine, context, query, wire, rows, aliases, *, prior=None):
    """Ephemeral coverage per purpose-bound pending key; never mutate drafts."""
    local = context.get('passage_session', {})
    value = evidence_packet.draft(engine, local, query, local['candidate_id'])
    pending = [row for row in value['read_requests'] if row['status'] == 'pending']
    refs = visible_refs(wire, rows, aliases)
    current = [row for row in rows if row['ref'] in refs]
    history, covered = {}, []
    for request in pending:
        key = request['request_key']
        history[key] = [list(span) for span in (prior[key] if prior is not None
                        else passage_review.delivered(engine, request['case_id'], request['source_hash']))]
        role = request['role']
        expected_case = value['binding']['query_case_id'] if role == 'a_refs' else value['binding']['candidate_id']
        expected_hash = value['binding']['query_source_hash'] if role == 'a_refs' else value['binding']['candidate_source_hash']
        if role not in evidence_packet.ROLES or (request['case_id'], request['source_hash']) != (expected_case, expected_hash):
            continue
        spans = [list(row['span_bytes']) for row in current
                 if (row['case_id'], row['source_hash']) == (request['case_id'], request['source_hash'])
                 and row.get('evidence_role', role) == role]
        if not evidence_packet.gaps(request['requested_span'], history[key] + spans):
            covered.append(key)
    return {'version': 1, 'binding': deepcopy(value['binding']),
            'revision': context['revision'], 'requests': deepcopy(pending),
            'historical_coverage': history, 'covered_keys': covered, 'visible_refs': refs}


def validate_visibility(engine, state, context, query, manifest):
    """Recheck final payload proof only after the matching successful receipt."""
    proof = manifest.get('review_evidence_visibility')
    if proof is None:
        return  # Legacy checkpoint compatibility, without optimistic coverage.
    request_id = manifest.get('request_id')
    receipt = state.pending_action
    if receipt is None and getattr(state, 'active_action', None):
        if state.active_action.get('request_id') == request_id:
            receipt = state.receipts.get(request_id)
    if (not receipt or receipt.get('request_id') != request_id
            or receipt.get('status') != 'success' or receipt.get('received_response') is not True
            or receipt.get('schema_validation') != 'passed'
            or receipt.get('telemetry_error')):
        raise HarnessError('Review visibility requires the matching valid receipt')
    admission = state.requests.get(request_id)
    if not admission:
        raise HarnessError('Review visibility admission missing')
    body = admission['payload'].encode('utf-8')
    if (proof.get('request_id') != request_id or proof.get('revision') != context.get('revision')
            or manifest['context'] != context
            or admission.get('cm_manifest_sha256') != fingerprint(manifest)
            or proof.get('payload_sha256') != sha256(body).hexdigest()
            or manifest.get('payload_sha256') != proof['payload_sha256']
            or proof.get('schema_sha256') != fingerprint(manifest['schema'])
            or manifest.get('schema_sha256') != proof.get('schema_sha256')
            or manifest.get('excerpts_sha256') != fingerprint(admission['excerpts'])):
        raise HarnessError('Review visibility binding mismatch')
    recomputed = visibility(engine, context, query, json.loads(body), admission['excerpts'],
                            manifest.get('wire_aliases', {}), prior=proof['historical_coverage'])
    for field in ('binding', 'revision', 'requests', 'historical_coverage', 'covered_keys', 'visible_refs'):
        if recomputed[field] != proof[field]:
            raise HarnessError('Review visibility proof mismatch')
    if admission['current_payload_source_refs'] != proof['visible_refs']:
        raise HarnessError('Review visibility delivery mismatch')
