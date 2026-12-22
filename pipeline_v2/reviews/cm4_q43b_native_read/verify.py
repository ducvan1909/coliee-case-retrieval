"""Verify immutable inputs and native mock delivery from saved fixture artifacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.reviews.cm4_q43b_native_read.analyze import analyze_case


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs', type=Path, required=True)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh Q4.3b report output required')
    inputs = read(args.results / 'INPUT_HASHES.json')
    for name, expected in inputs.items():
        assert sha256(Path(name).read_bytes()).hexdigest() == expected, name
    rows = []
    for record in read(args.specs):
        spec = read(Path(record['specification']))
        result = read(args.results / (record['case'] + '.json'))
        native = result['native']
        assert result['runtime_authority'] is False and result['provider_inference_requests'] == 0
        for name, expected in result['probe']['input_hashes'].items():
            assert sha256(Path(name).read_bytes()).hexdigest() == expected, name
        for name, expected in result['probe'].get('harness_code_binding', {}).items():
            assert sha256((ROOT / 'pipeline_v2/experiments/cm4_q43b_native_read' / name).read_bytes()).hexdigest() == expected, name
        if native['status'] == 'NATIVE_HTTP_MOCK_COMMITTED':
            directory = Path(spec['fixture_root']) / 'native_fixture'
            before, after = read(directory / 'BASELINE_PREPARED.json'), read(directory / 'NEXT_PREPARED.json')
            assert native['baseline_payload_sha256'] == native['baseline_expected_payload_sha256']
            assert native['real_network_calls'] == 0 and native['blocked_network_attempts'] == 0
            assert native['native_receipt_status'] == 'success'
            assert native['delivery'] == 'VERIFIED_ISOLATED_NATIVE_RECEIVED_RESPONSE_AND_BOUND_COVERAGE'
            assert native['native_low_cap_edge'] == 'VERIFIED_NATIVE_PROMPT_BUDGET_EXCEEDED_SEPARATE_CAP_FIXTURE'
            assert len(native['negative_checks']) == 7 and all(v.startswith('REJECTED') for v in native['negative_checks'].values())
            assert type(native['child_rss_bytes']) is int and native['child_rss_bytes'] > 0
            assert native['child_peak_working_set_bytes'] >= native['child_rss_bytes']
            source_request = read(Path(spec['q43_request_path']))
            inventory = read(Path(spec['q43_sources_path']))
            source_row = next(r for r in inventory['files'] if r['case_id'] == source_request['source']['case_id'])
            raw = (Path(inventory['root']) / source_row['path']).read_bytes()
            assert sha256(raw).hexdigest() == source_request['source']['source_hash'] == source_row['sha256']
            for item in after['manifest']['excerpts']:
                if item['case_id'] == source_row['case_id']:
                    assert item['source_hash'] == source_row['sha256']
                    assert raw[slice(*item['span_bytes'])] == item['text'].encode('utf-8')
            # Independent journal proof of both receipt/commit cycles.
            ledger = directory / 'native/events.sqlite3'
            with closing(sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                events = [dict(json.loads(record_text), seq=seq) for seq, record_text in
                          db.execute('SELECT seq,record FROM events WHERE seq >= ? ORDER BY seq', (source_request['scope']['cutoff_seq'],))]
            receipts = [read(directory / name) for name in ('MODELED_READ_RECEIPT.json', 'NEXT_REQUEST_RECEIPT.json')]
            for receipt, prepared in zip(receipts, (before, after)):
                rid = receipt['request_id']
                assert receipt['metadata']['request_id'] == rid
                assert receipt['input_tokens'] == prepared['input_tokens']
                assert any(e['kind'] == 'request_admitted' and e['request_id'] == rid for e in events)
                assert any(e['kind'] == 'request_result' and e['request_id'] == rid and e['status'] == 'success' and e['received_response'] is True for e in events)
            assert [e['kind'] for e in events] == ['request_admitted', 'request_result', 'action_started', 'action_result'] * 2
            row = analyze_case(record, spec, result)
            row['receipt_journal_check'] = 'TWO_SUCCESSFUL_NATIVE_CYCLES'
            rows.append(row)
        else:
            assert native.get('http_mock_calls', 0) == 0
            if record['historical']:
                assert native['status'] == 'NOT_ATTEMPTED_NO_AUTHORIZED_OFFER' and native['extra_text_bytes'] == 0
            rows.append(dict(case=record['case'], native_status=native['status'], checked=True))
    assert len(rows) == 20
    output.write_text(json.dumps(dict(cases=rows, input_files_unchanged=len(inputs), status='PASS',
                                      scope='NATIVE_HTTP_MOCK_AND_FIXTURE;NOT_REAL_DELIVERY_OR_VERDICT'), indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(cases=len(rows), input_files_unchanged=len(inputs), status='PASS')))


if __name__ == '__main__':
    main()
