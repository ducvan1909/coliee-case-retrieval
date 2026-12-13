"""Bounded logical recovery for confirmed truncated outputs, overlong survey
queries, repeated source context requests, and candidate/query/workflow reviews.

Unifies:
- Survey generation recovery (cm4-generation-recovery-v1): 640-char query guard,
  batch shrink 3 -> 2 -> 1, shared paragraph allowance across trusted generation
  and repeated-context failures.
- Review generation recovery (cm4-review-generation-recovery-v1): candidate,
  query, and workflow review length truncation recovery with max 2 repairs.
"""
from copy import deepcopy
from hashlib import sha256

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint

VERSION = 'cm4-generation-recovery-v1'
REVIEW_VERSION = 'cm4-review-generation-recovery-v1'
POLICY = {
    'version': VERSION,
    'retrieval_query_max_chars': 640,
    'max_repairs_per_work': 2,
    'exhausted_behavior': 'pause_with_evidence',
}
REVIEW_POLICY = {
    'version': REVIEW_VERSION,
    'max_repairs_per_work': 2,
    'exhausted_behavior': 'pause_with_evidence',
    'accept_json_prefix': False,
}
SURVEY_ACTIONS = ('assess_source_need', 'assess_source_needs')


def validate_policy(value):
    if value is None:
        return None
    if not isinstance(value, dict) or value != POLICY:
        raise ValueError('Invalid generation recovery policy')
    return deepcopy(value)


def query_schema_guard(node, policy, *, remove=False):
    """Apply or remove the retrieval_query maxLength guard on survey assess actions."""
    if policy is None:
        return node
    limit = policy['retrieval_query_max_chars']

    def walk(value, in_survey_assess=False):
        if isinstance(value, list):
            for item in value:
                walk(item, in_survey_assess)
            return
        if not isinstance(value, dict):
            return
        props = value.get('properties')
        if isinstance(props, dict):
            action_const = (props.get('action') or {}).get('const')
            if action_const in SURVEY_ACTIONS:
                in_survey_assess = True
            elif action_const is not None:
                in_survey_assess = False
            if in_survey_assess and isinstance(props.get('retrieval_query'), dict):
                rq = props['retrieval_query']
                if remove:
                    rq.pop('maxLength', None)
                else:
                    rq['maxLength'] = min(rq['maxLength'], limit) if 'maxLength' in rq else limit
        for child in value.values():
            walk(child, in_survey_assess)

    walk(node)
    return node


def overlong_query_only(action, schema, policy):
    """Accept repair only if this one constraint explains all schema rejection."""
    if policy is None:
        return False
    from jsonschema import Draft202012Validator
    if Draft202012Validator(schema).is_valid(action):
        return False
    relaxed = deepcopy(schema)
    query_schema_guard(relaxed, policy, remove=True)
    return Draft202012Validator(relaxed).is_valid(action)


def confirmed_length(error, metadata, telemetry, admission):
    """Require final known usage; local input estimates/HTTP timing are not truth."""
    if error not in ('openrouter_length_truncated', 'modal_incomplete_generation'):
        return False
    if (getattr(telemetry, 'unknown', False) or metadata.get('finish_reason') != 'length'
            or metadata.get('submission_attempted') is not True or not metadata.get('call_id')):
        return False
    counts = (getattr(telemetry, 'input_tokens', None), getattr(telemetry, 'output_tokens', None))
    if any(type(value) is not int or value < 0 for value in counts):
        return False
    if not 0 < counts[1] <= admission['output_token_cap']:
        return False
    if error == 'openrouter_length_truncated':
        details = (metadata.get('api_usage') or {}).get('completion_tokens_details')
        return (metadata.get('http_status') == 200 and isinstance(details, dict)
                and type(details.get('reasoning_tokens')) is int
                and details['reasoning_tokens'] == 0
                and metadata.get('reasoning_output_present') is False)
    return all(isinstance(metadata.get(key), str) and metadata[key]
               for key in ('model', 'revision', 'vllm_version', 'gpu'))


def _paragraph_span(engine, span):
    """Map a survey span to its enclosing paragraph span for shared work allowance."""
    if not span:
        return None
    for row in getattr(engine.harness, 'query_paragraphs', ()):
        left, right = row['span_bytes']
        if left <= span[0] < right:
            return [left, right]
    return list(span)


def _remaining(engine, context, span):
    from . import survey_completion, survey_policy
    return survey_policy.intersection(survey_completion.snapshot(engine, context)['unassessed_spans'], span)


def review_work(engine, context, events=None):
    """Bind review failures to the active query/candidate, not changing read views."""
    if context.get('survey', {}).get('phase') != 'retrieval':
        return None
    from . import query_review
    events = engine._events() if events is None else events
    active = query_review.active(events, context)
    if (not active or active.get('need_id') != context.get('need_id')
            or (context.get('candidate_id') and (context['candidate_id'] not in active.get('candidate_ids', [])
                or context['candidate_id'] in active.get('candidate_conclusions', {})))):
        return {
            'kind': 'workflow_review',
            'source_hash': engine.harness.identity.query_source_hash,
            'query_id': active.get('query_id') if active else None,
            'need_id': active.get('need_id') if active else None,
            'candidate_id': None,
            'workflow_sha256': fingerprint({
                key: context.get(key)
                for key in ('query_conclusions', 'candidate_conclusions', 'source_gate_searches')
            }),
        }
    candidate = context.get('candidate_id')
    return {
        'kind': 'candidate_review' if candidate else 'query_review',
        'source_hash': engine.harness.identity.query_source_hash,
        'query_id': active['query_id'],
        'need_id': context.get('need_id'),
        'candidate_id': candidate,
    }


def evidence_binding(manifest):
    refs = {row['ref'] for row in manifest.get('excerpts', [])}
    return fingerprint({
        'coverage': manifest.get('coverage'),
        'excerpts': manifest.get('excerpts'),
        'evidence_wire_aliases': {key: value for key, value in manifest.get('wire_aliases', {}).items() if value in refs},
        'schema': manifest.get('schema'),
        'dispatch_m6': manifest.get('dispatch_m6'),
    })


def _survey_evidence_boundaries(engine, rows):
    """Retire old failures after a successful assessment with newly delivered bytes.

    Keep cumulative visibility per paragraph so revisiting an earlier view cannot
    replenish the repair allowance. Read the immutable admissions for legacy
    receipts as well as new ones, without relying on changing wire bindings.
    """
    from . import survey_policy
    source_hash = engine.harness.identity.query_source_hash
    seen = {}
    admissions = {}
    actions = {}
    boundaries = {}
    for index, event in enumerate(rows):
        kind = event.get('kind')
        if kind == 'request_admitted':
            context = event.get('cm_context') or {}
            source = context.get('query_span_record') or {}
            if (context.get('survey', {}).get('phase') != 'survey'
                    or source.get('source_hash') != source_hash):
                continue
            paragraph = _paragraph_span(engine, source.get('span_bytes'))
            if not paragraph:
                continue
            key = tuple(paragraph)
            spans = []
            for excerpt in event.get('excerpts', []):
                span = excerpt.get('span_bytes')
                text = excerpt.get('text')
                if (excerpt.get('source_hash') != source_hash or not isinstance(text, str)
                        or not isinstance(span, (list, tuple)) or len(span) != 2
                        or any(type(value) is not int for value in span)
                        or span[0] < 0 or span[1] <= span[0]):
                    continue
                raw = text.encode('utf-8')
                if (len(raw) != span[1] - span[0]
                        or sha256(raw).hexdigest() != excerpt.get('text_sha256')):
                    continue
                spans.append(list(span))
            previous = seen.get(key, [])
            novel = bool(survey_policy.subtract(spans, previous))
            admissions[event['request_id']] = (key, novel)
            seen[key] = survey_policy.union([*previous, *spans])
        elif kind == 'action_started':
            action = event.get('action') or {}
            admission = admissions.get(event.get('request_id'))
            if action.get('action') in SURVEY_ACTIONS and admission:
                args = action.get('args') or {}
                assessments = (args.get('assessments', []) if action['action'] == 'assess_source_needs'
                               else [args.get('assessment') or {}])
                if any(assessment.get('source_hash') == source_hash
                       and assessment.get('paragraph_span_bytes') == list(admission[0])
                       for assessment in assessments):
                    actions[event['action_id']] = admission
        elif kind == 'action_result' and event.get('status') == 'success':
            admission = actions.get(event.get('action_id'))
            if admission and admission[1]:
                boundaries[admission[0]] = index
    return boundaries


def pending(engine, context, events=None, *, span=None):
    """Return the most recent unresolved failed work across survey and review phases."""
    if not getattr(engine, 'generation_recovery_policy', None):
        return None
    rows = engine._events() if events is None else events
    # 1. Review phase: candidate / query / workflow review length recovery
    rwork = review_work(engine, context, rows)
    if rwork is not None:
        successes = []
        for index in range(len(rows) - 1, -1, -1):
            event = rows[index]
            if event.get("kind") == "action_result" and event.get("status") == "success":
                successes.append(index)
            marker = event.get('cm_generation_recovery') if event.get('kind') == 'request_result' else None
            if marker and marker.get('version') == REVIEW_VERSION and marker.get('work') == rwork:
                for boundary in reversed(successes):
                    prior = rows[:boundary]
                    before = next((row['cm_context'] for row in reversed(prior)
                                   if 'cm_context' in row), None)
                    if before and review_work(engine, before, prior) == rwork:
                        return None
                return deepcopy(marker)
        return None
    # 2. Survey phase: shared paragraph allowance across trusted generation + repeated-context failures
    source_hash = engine.harness.identity.query_source_hash
    target_para = _paragraph_span(engine, span) if span is not None else None
    latest = None
    distinct_requests = {}
    boundaries = _survey_evidence_boundaries(engine, rows)
    for index, event in enumerate(rows):
        marker = event.get('cm_generation_recovery') if event.get('kind') == 'request_result' else None
        if not marker or marker.get('version') != VERSION:
            continue
        work = marker.get('work') or {}
        if work.get('source_hash') != source_hash:
            continue
        work_para = work.get('paragraph_span') or _paragraph_span(engine, work.get('span_bytes'))
        if target_para is not None and work_para != target_para:
            continue
        remaining = _remaining(engine, context, work_para or work['span_bytes'])
        if not remaining:
            # Full paragraph settlement retires earlier failures.
            distinct_requests.pop(tuple(work_para or work['span_bytes']), None)
            continue
        key = tuple(work_para or work['span_bytes'])
        if index < boundaries.get(key, -1):
            continue
        bucket = distinct_requests.setdefault(key, {})
        bucket[marker['request_id']] = marker
    # Select the most recent active unresolved marker
    for index in range(len(rows) - 1, -1, -1):
        event = rows[index]
        marker = event.get('cm_generation_recovery') if event.get('kind') == 'request_result' else None
        if not marker or marker.get('version') != VERSION:
            continue
        work = marker.get('work') or {}
        if work.get('source_hash') != source_hash:
            continue
        work_para = work.get('paragraph_span') or _paragraph_span(engine, work.get('span_bytes'))
        if target_para is not None and work_para != target_para:
            continue
        remaining = _remaining(engine, context, work_para or work['span_bytes'])
        if not remaining:
            continue
        if work.get('unassessed_sha256') and work.get('span_bytes'):
            sub_rem = _remaining(engine, context, work['span_bytes'])
            if not sub_rem:
                continue
        key = tuple(work_para or work['span_bytes'])
        if index < boundaries.get(key, -1):
            continue
        count = len(distinct_requests.get(key, {}))
        resolved = deepcopy(marker)
        resolved['failures'] = max(resolved['failures'], count)
        resolved['max_items'] = max(1, 3 - resolved['failures'])
        resolved['exhausted'] = resolved['failures'] > POLICY['max_repairs_per_work']
        if resolved['exhausted']:
            return resolved
        if latest is None:
            latest = resolved
    return latest


def record(engine, manifest, request_id, *, reason='confirmed_output_length'):
    """Build the next receipt marker before accounting closes this request."""
    context = manifest['context']
    # 1. Review phase
    rwork = review_work(engine, context)
    if rwork is not None:
        previous = pending(engine, context)
        failures = previous['failures'] + 1 if previous and previous.get('work') == rwork else 1
        return {
            'version': REVIEW_VERSION,
            'work': deepcopy(rwork),
            'request_id': request_id,
            'failures': failures,
            'max_items': 1,
            'reason': 'review_output_length',
            'evidence_sha256': evidence_binding(manifest),
            'exhausted': failures > REVIEW_POLICY['max_repairs_per_work'],
        }
    # 2. Survey phase
    source = context.get('query_span_record')
    if not isinstance(source, dict) or source.get('source_hash') != engine.harness.identity.query_source_hash:
        return None
    if context.get('survey', {}).get('phase') != 'survey':
        return None
    if reason != 'repeated_source_context' and not any(
        row['properties']['action']['const'] in SURVEY_ACTIONS
        for row in manifest['schema'].get('anyOf', [])
    ):
        return None
    para_span = _paragraph_span(engine, source['span_bytes'])
    remaining = _remaining(engine, context, para_span)
    if not remaining:
        return None
    previous = pending(engine, context, span=para_span)
    if previous is not None:
        work = deepcopy(previous['work'])
        work['paragraph_span'] = para_span
        failures = previous['failures'] + 1
    else:
        work = {
            'source_hash': source['source_hash'],
            'span_bytes': list(source['span_bytes']),
            'paragraph_span': para_span,
            'unassessed_sha256': fingerprint(_remaining(engine, context, source['span_bytes']) or remaining),
        }
        failures = 1
    return {
        'version': POLICY['version'],
        'work': work,
        'request_id': request_id,
        'failures': failures,
        'max_items': max(1, 3 - failures),
        'reason': reason,
        'exhausted': failures > POLICY['max_repairs_per_work'],
    }


def feedback(marker):
    if marker.get('version') == REVIEW_VERSION:
        work = marker['work']
        return {
            'code': 'confirmed_review_output_length',
            'failed_request_id': marker['request_id'],
            'repair_number': marker['failures'],
            'query_id': work['query_id'],
            'candidate_case': work.get('candidate_id'),
            'guidance': (
                'The previous response was cut off and no part was executed. '
                'Continue the same query and candidate review with the supplied evidence. '
                'Return one complete compact JSON action. Use a short reason with no quoted '
                'passage text; close every string and brace, then stop immediately. '
                'Do not add whitespace padding, repeat text, infer a prior truncated decision, '
                'or skip unfinished review work.'
            ),
        }
    if marker.get('reason') == 'repeated_source_context':
        return {
            'code': 'repeated_source_context',
            'failed_request_id': marker['request_id'],
            'repair_number': marker['failures'],
            'max_items': marker['max_items'],
            'guidance': (
                'The same source evidence has already been requested. '
                'Do not repeat the unchanged context request. Use newly offered read-only neighbor '
                'context if present. Assess the primary span when supported, or choose '
                'source_context_unavailable when offered if the visible source remains insufficient.'
            ),
        }
    return {
        'code': marker.get('reason', 'confirmed_output_length'),
        'failed_request_id': marker['request_id'],
        'repair_number': marker['failures'],
        'max_items': marker['max_items'],
        'guidance': (
            'The preceding output was truncated or exceeded the retrieval query character guard; no part was executed. '
            'Use a short non-repeating retrieval_query and fewer source decisions. '
            'Do not copy keywords repeatedly or mark unread source as assessed.'
        ),
    }


def diagnostic(marker):
    return {
        'version': marker.get('version', POLICY['version']),
        'code': 'generation_recovery_exhausted',
        'detail': 'Generation or repeated-context recovery exhausted the repair allowance for unchanged work.',
        'recovery': deepcopy(marker),
    }
