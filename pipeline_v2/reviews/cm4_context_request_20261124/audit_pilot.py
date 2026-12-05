"""Read-only audit of the 150-turn missing-context pilot, no providers."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'cache/cm4-rendered-fit-pilot-20261124-191750'
OUT = Path(__file__).resolve().parent


def hashes():
    return {str(path.relative_to(RUN)): sha256(path.read_bytes()).hexdigest()
            for path in RUN.rglob('*') if path.is_file()}


if __name__ == '__main__':
    before = hashes()
    with sqlite3.connect((RUN / 'session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
        events = [dict(json.loads(record), seq=seq)
                  for seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq')]
    replies = {row['request_id']: row for row in events if row['kind'] == 'request_result'}
    turns = []
    for index, request in enumerate((row for row in events if row['kind'] == 'request_admitted'), 1):
        payload = json.loads(request['payload'])
        reply = replies[request['request_id']]
        action = reply.get('action') or {}
        args = action.get('args', {})
        args = args.get('assessment', args)
        turns.append({'turn': index, 'seq': request['seq'], 'request_id': request['request_id'],
            'input_tokens': request['admitted_input_tokens'], 'output_tokens': reply.get('output_tokens'),
            'status': reply['status'], 'provider_latency_ms': reply.get('provider_latency_ms'),
            'spans': [row['span_bytes'] for row in payload['excerpts']],
            'text_sha256': [sha256(row['text'].encode()).hexdigest() for row in payload['excerpts']],
            'source_read': payload['m6'].get('survey_read'), 'action': action.get('action'),
            'decision': args.get('decision'), 'missing_context': args.get('missing_context'),
            'progress_warning': payload['last_action_feedback'].get('progress_warning')})
    stuck = [row for row in turns if row['decision'] == 'need_more_context' and row['spans'] == [[1899,1953]]]
    result = json.loads((RUN / 'result.json').read_bytes())
    report = {'run_dir': str(RUN.relative_to(ROOT)), 'artifact_hashes': before,
        'usage': result['state']['usage'], 'stop_reason': result['state']['stop_reason'],
        'prediction': result['state']['prediction'], 'source_survey': result['source_survey'],
        'empty_excerpt_requests': sum(not row['spans'] for row in turns),
        'same_fragment_context_requests': len(stuck),
        'same_fragment_input_tokens': sum(row['input_tokens'] for row in stuck),
        'same_fragment_output_tokens': sum(row['output_tokens'] or 0 for row in stuck),
        'turns': turns, 'new_provider_requests': 0}
    assert before == hashes(), 'Historical run changed during read-only audit'
    (OUT / 'pilot_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('empty_excerpt_requests', 'same_fragment_context_requests',
        'same_fragment_input_tokens', 'same_fragment_output_tokens', 'stop_reason', 'new_provider_requests')}))
