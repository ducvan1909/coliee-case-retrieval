"""Terminal-only survey accounting. No new decision, stop rule or model input."""
from collections import Counter
from copy import deepcopy
from datetime import datetime
import json

from pipeline_v2.experiments.context_manager_v2 import survey_policy


def collect(engine):
    events = engine.events()
    admissions, results, phases, flags, received = {}, {}, {}, {}, []
    totals = {}
    counters = Counter()
    for event in events:
        if event['kind'] == 'request_admitted':
            payload = json.loads(event['payload'])
            phase = payload.get('m6', {}).get('source_survey', {}).get('phase', 'unclassified')
            phases[event['request_id']] = phase
            admissions[event['request_id']] = event
            flags[event['request_id']] = deepcopy(payload.get('m6', {}).get('survey_read', {}))
        elif event['kind'] == 'request_result':
            results[event['request_id']] = event
        elif event['kind'] == 'action_started':
            action = event.get('action', {})
            counters[action.get('action', 'unclassified')] += 1
    for request_id, admission in admissions.items():
        phase = phases[request_id]
        row = totals.setdefault(phase, {'requests': 0, 'retries': 0,
            'admitted_input_tokens': 0, 'known_input_tokens': 0, 'known_output_tokens': 0,
            'unknown_input_receipts': 0, 'unknown_output_receipts': 0,
            'known_provider_latency_ms': 0, 'unknown_latency_receipts': 0,
            'known_transport_elapsed_ms': 0, 'missing_results': 0, 'statuses': {}})
        row['requests'] += 1
        row['retries'] += int(bool(admission.get('retry_of')))
        row['admitted_input_tokens'] += admission['admitted_input_tokens']
        result = results.get(request_id)
        if result is None:
            row['missing_results'] += 1
            # Unreceipted admissions are unknown, never zero-cost.
            for key in ('unknown_input_receipts', 'unknown_output_receipts', 'unknown_latency_receipts'):
                row[key] += 1
            continue
        status = result['status']
        row['statuses'][status] = row['statuses'].get(status, 0) + 1
        for field, known, unknown in (
            ('input_tokens', 'known_input_tokens', 'unknown_input_receipts'),
            ('output_tokens', 'known_output_tokens', 'unknown_output_receipts'),
            ('provider_latency_ms', 'known_provider_latency_ms', 'unknown_latency_receipts')):
            if result.get(field) is None:
                row[unknown] += 1
            else:
                row[known] += result[field]
        row['known_transport_elapsed_ms'] += result.get('transport_elapsed_ms') or 0
        if result.get('received_response'):
            received.extend(r['span_bytes'] for r in admission['excerpts']
                if r['case_id'] == engine.harness.identity.query_id
                and r['source_hash'] == engine.harness.identity.query_source_hash)
    context = engine.context()
    survey = context['survey']
    for row in totals.values():
        row['input_tokens'] = None if row['unknown_input_receipts'] else row['known_input_tokens']
        row['output_tokens'] = None if row['unknown_output_receipts'] else row['known_output_tokens']
    admitted_order = [{'request_id': key, 'phase': phases[key],
        'span_bytes': [r['span_bytes'] for r in admission['excerpts']
                      if r['case_id'] == engine.harness.identity.query_id],
        'boundary_flags': flags[key]}
        for key, admission in admissions.items()]
    durations = {}
    for phase in totals:
        calls = [a for key, a in admissions.items() if phases[key] == phase]
        starts = [datetime.fromisoformat(a['at_utc']) for a in calls]
        ends = [datetime.fromisoformat(results[a['request_id']]['at_utc']) for a in calls
                if a['request_id'] in results]
        durations[phase] = ((max(ends) - min(starts)).total_seconds() if starts and ends else None)
    return {'version': 'cm4-terminal-survey-audit-v1', 'by_phase': totals,
        'phase_first_admission_to_last_receipt_seconds': durations,
        'phase_duration_scope': 'Includes waits/gaps between receipts; excludes final action after last receipt; not GPU idle',
        'coverage': survey_policy.coverage(context, engine.harness.query_paragraphs,
            engine.harness.identity.query_source_hash, received),
        'read_order': admitted_order, 'action_counts': dict(counters),
        'needs': deepcopy(context.get('source_gate', {})),
        'survey_state': {key: deepcopy(survey[key]) for key in (
            'phase', 'completion', 'skipped', 'deferred_regions', 'long_sentence_draft') if key in survey},
        'gold_included': False, 'semantic_completeness_verified': False}
