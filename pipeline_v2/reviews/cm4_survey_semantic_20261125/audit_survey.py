"""Snapshot the completed survey prefix read-only; never run or alter providers."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import statistics

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'cache/cm4-survey-budget-final-20261125'
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'data/task1_train_files_2026/cases/021095.txt'


if __name__ == '__main__':
    with sqlite3.connect((RUN / 'session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        events = [{'seq': seq, **json.loads(record)} for seq, record in
                  db.execute('SELECT seq,record FROM events ORDER BY seq')]
    close = next(event for event in events if
        event.get('cm_context', {}).get('survey', {}).get('phase') == 'retrieval')
    prefix = [event for event in events if event['seq'] <= close['seq']]
    context = close['cm_context']
    closure = next(row for row in context['survey']['closures']
                   if row['closure_id'] == context['survey']['completion'])
    raw = SOURCE.read_bytes()
    digest = sha256(raw).hexdigest()
    assert digest == closure['coverage']['source_hash']
    admissions = [event for event in prefix if event['kind'] == 'request_admitted']
    replies = [event for event in prefix if event['kind'] == 'request_result']
    turns = {event['request_id']: index+1 for index, event in enumerate(admissions)}
    started = {event['action_id']: event for event in prefix if event['kind'] == 'action_started'}
    first_turn = {}
    for event in prefix:
        if event.get('cm_context'):
            action = started.get(event.get('action_id'), {})
            turn = turns.get(action.get('request_id'))
            for key in event['cm_context'].get('source_gate', {}):
                first_turn.setdefault(key, turn)
    decisions, verified = [], 0
    for key, row in sorted(context['source_gate'].items(), key=lambda pair: pair[1]['visible_span_bytes']):
        assert row['source_hash'] == digest
        for item in [row.get('proposition'), *row.get('a_supports', [])]:
            if item is None:
                continue
            left, right = item['span_bytes']
            assert raw[left:right].decode('utf-8') == item['text'], key
            verified += 1
        spans = row.get('settled_spans') or [row['visible_span_bytes']]
        entry = {'source_need_ref': key, 'first_turn': first_turn[key], 'decision': row,
            'selected_source_spans': spans,
            'selected_source_texts': [raw[left:right].decode('utf-8') for left, right in spans],
            'paragraph_source_text': raw[slice(*row['paragraph_span_bytes'])].decode('utf-8'),
            'closure_query_text': closure['permits'].get(key, {}).get('query_text')}
        if key in closure['permits']:
            query = closure['permits'][key]
            assert sha256(query['query_text'].encode()).hexdigest() == query['query_sha256']
        decisions.append(entry)
    counts = [event['admitted_input_tokens'] for event in admissions]
    summary = {'run': str(RUN.relative_to(ROOT)), 'source': str(SOURCE.relative_to(ROOT)),
        'source_sha256': digest, 'source_raw_file_bytes': len(raw),
        'snapshot_last_seq': events[-1]['seq'], 'survey_closure_seq': close['seq'],
        'closure_id': closure['closure_id'], 'survey_requests': len(admissions),
        'survey_statuses': dict(Counter(event['status'] for event in replies)),
        'survey_actions': dict(Counter(event['action']['action'] for event in started.values())),
        'gate_statuses': dict(Counter(row['status'] for row in context['source_gate'].values())),
        'negative_reason_codes': dict(Counter(row['reason_code'] for row in context['source_gate'].values()
                                              if row['status'] == 'screened')),
        'closure_permits': len(closure['permits']), 'coverage': closure['coverage'],
        'verified_primary_or_support_spans': verified,
        'reported_input_tokens': sum(event.get('input_tokens') or 0 for event in replies),
        'reported_output_tokens': sum(event.get('output_tokens') or 0 for event in replies),
        'reported_provider_latency_ms': sum(event.get('provider_latency_ms') or 0 for event in replies),
        'observed_transport_elapsed_ms': sum(event.get('transport_elapsed_ms') or 0 for event in replies),
        'request_input_tokens': {'min': min(counts), 'median': statistics.median(counts), 'max': max(counts)},
        'first_admission_to_closure_seconds': (datetime.fromisoformat(close['at_utc']) -
            datetime.fromisoformat(admissions[0]['at_utc'])).total_seconds(),
        'malformed_turns': [turns[event['request_id']] for event in replies if event['status'] != 'success'],
        'new_provider_requests': 0,
        'limits': 'Observed byte coverage and source-bound protocol only; model decisions are not gold. '
                  'This audits the first survey closure only, not retrieval or the pending controller call.'}
    (OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'decisions.json').write_text(json.dumps(decisions, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
