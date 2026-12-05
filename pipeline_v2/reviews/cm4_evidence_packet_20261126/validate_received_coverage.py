"""Compare incremental receipt coverage with an independent historical reducer."""
from collections import defaultdict
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot


def merge(rows):
    out = []
    for left, right in sorted(rows):
        if out and left <= out[-1][1]:
            out[-1][1] = max(out[-1][1], right)
        else:
            out.append([left, right])
    return out


def main():
    source = ROOT / 'cache/cm4-dual-review-replay-021095-final-20261125/session/events.sqlite3'
    rt = RuntimeSnapshot(None)
    history = defaultdict(list)
    receipts = admissions = unknown = 0
    started = perf_counter()
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as db:
        for seq, body in db.execute('SELECT seq,record FROM events ORDER BY seq'):
            event = {'seq': seq, **json.loads(body)}
            if event['kind'] not in ('request_admitted', 'request_result'):
                continue
            before = {key: list(map(list, spans)) for key, spans in rt.received_coverage.items()}
            rt._index(event)
            if event['kind'] == 'request_admitted':
                admissions += 1
                assert rt.received_coverage == before
                continue
            receipts += 1
            if not event.get('received_response'):
                unknown += 1
                assert rt.received_coverage == before
                continue
            admission = rt.requests[event['request_id']]
            refs = set(admission['current_payload_source_refs'])
            changed = set()
            for row in admission['excerpts']:
                if row['ref'] in refs:
                    key = row['case_id'], row['source_hash']
                    history[key].append(row['span_bytes'])
                    changed.add(key)
            for key in changed:
                assert rt.received_coverage[key] == merge(history[key]), (seq, key)
    result = {'passed': True, 'admissions': admissions, 'receipts': receipts,
        'unknown_or_not_received': unknown, 'sources': len(history),
        'raw_received_intervals': sum(map(len, history.values())),
        'merged_intervals': sum(map(len, rt.received_coverage.values())),
        'elapsed_ms': (perf_counter() - started) * 1000, 'provider_calls': 0,
        'limits': 'Read-only historical request index replay; compares byte coverage, not semantic judgments or whole Engine timing.'}
    (OUT / 'received_coverage_validation.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
