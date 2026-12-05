"""Read-only audit of the stopped pilot; never opens a provider or writes its run."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'cache/cm4-model-survey-pilot-20261124-165720'
OUT = Path(__file__).resolve().parent


def hashes():
    return {str(path.relative_to(RUN)): sha256(path.read_bytes()).hexdigest()
            for path in RUN.rglob('*') if path.is_file()}


if __name__ == '__main__':
    before = hashes()
    with sqlite3.connect((RUN / 'session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
        events = [dict(json.loads(record), seq=seq)
                  for seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq')]
    requests = [row for row in events if row['kind'] == 'request_admitted']
    turns = []
    for index, request in enumerate(requests, 1):
        payload = json.loads(request['payload'])
        tools = [item['name'] for item in payload['available_tools']]
        action = next((row.get('action') for row in events if row['kind'] == 'request_result'
                       and row['request_id'] == request['request_id']), None)
        if action is not None:
            action = {'action': action['action'], 'region_ref': action['args'].get('region_ref')}
        turns.append({'turn': index, 'seq': request['seq'], 'request_id': request['request_id'],
                      'input_tokens': request['admitted_input_tokens'],
                      'source_spans': [row['span_bytes'] for row in payload['excerpts']],
                      'fallback': payload['last_action_feedback'].get('query_context_fallback'),
                      'guidance': payload['last_action_feedback'].get('guidance'),
                      'available_tools': tools, 'action': action})
    result = json.loads((RUN / 'result.json').read_bytes())
    empty = [turn for turn in turns if not turn['source_spans']]
    report = {'run_dir': str(RUN.relative_to(ROOT)), 'historical_artifact_hashes': before,
              'usage': result['state']['usage'],
              'stop_reason': result['state']['stop_reason'],
              'prediction': result['state']['prediction'],
              'source_survey': result['source_survey'],
              'empty_excerpt_requests': len(empty),
              'empty_excerpt_input_tokens': sum(turn['input_tokens'] for turn in empty),
              'turns': turns, 'new_provider_requests': 0}
    assert before == hashes(), 'Historical artifact changed during read-only audit'
    (OUT / 'pilot_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('empty_excerpt_requests', 'empty_excerpt_input_tokens',
                                                  'stop_reason', 'new_provider_requests')}))
