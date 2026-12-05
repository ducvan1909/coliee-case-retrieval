"""Isolate metadata projection on historical wire packets, bytes not tokens."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-host-fixes-pilot-20261125-002954'
SOURCE = ROOT / 'data/task1_train_files_2026/cases/021095.txt'
MODULE_PATH = ROOT / 'pipeline_v2/experiments/context_manager_v2/survey_budget.py'


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


if __name__ == '__main__':
    project = runpy.run_path(str(MODULE_PATH))['project']
    with sqlite3.connect((RUN / 'session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
        admissions = [event for _seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq')
                      if (event := json.loads(record))['kind'] == 'request_admitted']
    raw = SOURCE.read_bytes()
    checks = []
    for turn in (1, 64, 109, 129):
        original = json.loads(admissions[turn-1]['payload'])
        snapshot = encoded(original)
        projected = project(deepcopy(original))
        assert encoded(original) == snapshot
        assert original['excerpts'] == projected['excerpts']
        for excerpt in original['excerpts']:
            if excerpt['case_id'] == '021095.txt':
                start, end = excerpt['span_bytes']
                assert raw[start:end].decode('utf-8') == excerpt['text']
        checks.append({'turn': turn, 'before_wire_bytes': len(snapshot),
            'after_projection_wire_bytes': len(encoded(projected)),
            'before_m6_bytes': len(encoded(original['m6'])),
            'after_m6_bytes': len(encoded(projected['m6'])),
            'before_settled_intervals': len(original['m6'].get('settled_source_spans', [])),
            'after_visible_settled_intervals': len(projected['m6'].get('settled_source_spans', [])),
            'original_raw_spans_unchanged': [row['span_bytes'] for row in original['excerpts']]})
    report = {'projection_sha256': sha256(MODULE_PATH.read_bytes()).hexdigest(),
        'source_sha256': sha256(raw).hexdigest(), 'provider_requests': 0, 'checks': checks,
        'limitations': 'Metadata projection only on old already-aliased wire payloads. '
            'No new tool descriptors, source fitting, full context rebuild, exact tokenizer, '
            'admission/resume, inference, semantic equivalence or end-to-end savings measured.'}
    (OUT / 'projection_bytes.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for check in checks:
        print(json.dumps(check), flush=True)
