"""Read-only historical context seeds with real source/tokenizer, no provider.

This is not a replay of the complete historical runtime or model decisions.
Only canonical context/exposure and paragraph extents are restored in a new
fixture engine. Historical receipts are comparison points, not new predictions.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2.live import binding
from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit_acceptance as fixtures

RUN = ROOT / 'cache/cm4-host-fixes-pilot-20261125-002954'
OUT = Path(__file__).resolve().parent


def historical():
    path = RUN / 'session/events.sqlite3'
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        return [{'seq': seq, **json.loads(record)} for seq, record in
                db.execute('SELECT seq, record FROM events ORDER BY seq')]


def measure():
    events = historical()
    raw = fixtures.SOURCE.read_bytes()
    admissions = [row for row in events if row['kind'] == 'request_admitted']
    outcomes = {row['request_id']: row for row in events if row['kind'] == 'request_result'}
    contexts = [row for row in events if row.get('cm_context')]
    extents = {row['paragraph_handle']: row['paragraph_span_bytes']
               for item in contexts for row in item['cm_context'].get('source_gate', {}).values()}
    paragraphs = tuple({**row, 'span_bytes': extents.get(row['handle'], row['span_bytes'])}
                       for row in fixtures.query_paragraphs(raw))
    checks = []
    for turn in (1, 64, 109, 129, 130):
        admission = admissions[turn-1] if turn <= len(admissions) else None
        seq = admission['seq'] if admission else events[-1]['seq'] + 1
        prior = [row for row in contexts if row['seq'] < seq]
        context = deepcopy(prior[-1]['cm_context']) if prior else None
        exposure = [span for row in admissions if row['seq'] < seq and
                    outcomes[row['request_id']].get('received_response')
                    for excerpt in row.get('excerpts', [])
                    if excerpt['case_id'] == '021095.txt'
                    for span in [excerpt['span_bytes']]]
        with TemporaryDirectory() as temporary:
            with patch.object(fixtures, 'query_paragraphs', return_value=paragraphs):
                engine, tools, transport = fixtures.SurveyReadFitAcceptanceTests().build_engine(
                    Path(temporary) / 'session', raw)
            if context:
                # A disposable in-memory seed is deliberate: historical events
                # bind another run/config and are not inserted as synthetic
                # accepted decisions into the new fixture's durable ledger.
                engine._runtime.context = deepcopy(context)
            engine._runtime.delivered[('021095.txt', tools.a.source_hash)] = deepcopy(exposure)
            before_context, before_events = engine.context(), engine.events()
            before_coverage = engine.inspect()['source_survey']['coverage']
            started = perf_counter()
            try:
                packet = engine.prepare(admit=False)
                elapsed = (perf_counter() - started) * 1000
                actual = transport.verify_frozen_request(encode(packet['payload']),
                    packet['manifest']['schema'], packet['manifest']['cm_prompt_spec'])[1]
                assert actual == packet['input_tokens']
                assert engine.context() == before_context
                assert engine.events() == before_events
                assert engine.inspect()['source_survey']['coverage'] == before_coverage
                spans = [row['span_bytes'] for row in packet['manifest']['excerpts']]
                assert spans
                for excerpt in packet['manifest']['excerpts']:
                    start, end = excerpt['span_bytes']
                    assert raw[start:end].decode('utf-8') == excerpt['text']
                    assert sha256(raw[start:end]).hexdigest() == excerpt['text_sha256']
                wire = packet['payload']
                parts = {key: len(encode(value)) for key, value in wire.items()}
                m6_parts = {key: len(encode(value)) for key, value in wire['m6'].items()}
                checks.append({'turn': turn, 'status': 'ready', 'input_tokens': actual,
                    'historical_input_tokens': admission['admitted_input_tokens'] if admission else None,
                    'historical_raw_spans': [row['span_bytes'] for row in admission['excerpts']] if admission else None,
                    'offered_spans': spans, 'raw_bytes': sum(end-start for start, end in spans),
                    'compile_ms': round(elapsed, 3), 'wire_part_bytes': parts, 'm6_part_bytes': m6_parts,
                    'assessed_bytes_unchanged': before_coverage['assessed_bytes'],
                    'preview_read_only': True, 'canonical_source_verified': True})
            except Exception as exc:
                checks.append({'turn': turn, 'status': 'error', 'type': type(exc).__name__,
                    'message': str(exc), 'compile_ms': round((perf_counter()-started)*1000, 3)})
    return {'code_binding': binding(), 'source_sha256': sha256(raw).hexdigest(),
            'provider_requests': 0, 'historical_source': str(RUN.relative_to(ROOT)), 'checks': checks,
            'limitations': 'Canonical historical context/exposure seeds with fixture retrieval and original source/tokenizer. '
                'Not a full ledger replay, admission/resume experiment, live inference, semantic assessment or F1. '
                'Historical feedback/repair events are not restored; historical token totals are contextual comparison only.'}


if __name__ == '__main__':
    report = measure()
    name = sys.argv[1] if len(sys.argv) > 1 else 'prefix_measurements.json'
    (OUT / name).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for row in report['checks']:
        print(json.dumps({key: value for key, value in row.items()
                          if key not in ('wire_part_bytes', 'm6_part_bytes')}, ensure_ascii=False), flush=True)
    raise SystemExit(0 if all(row['status'] == 'ready' for row in report['checks']) else 1)
