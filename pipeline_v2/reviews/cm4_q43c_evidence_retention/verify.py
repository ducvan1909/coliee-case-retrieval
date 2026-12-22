"""Check source digests, native trace, paired costs and receipt journals offline."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q43c_evidence_retention.coverage import compare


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
        raise ValueError('Fresh Q4.3c report output required')
    hashes = read(args.results / 'INPUT_HASHES.json')
    for filename, expected in hashes.items():
        assert sha256(Path(filename).read_bytes()).hexdigest() == expected, filename
    cases, paired, nonexecuted_binding_differences = [], {}, []
    control = {r['case']: r for r in read(ROOT / 'pipeline_v2/reviews/cm4_q43b_native_read/ANALYSIS.json')}
    for record in read(args.specs):
        spec = read(Path(record['specification']))
        result = read(args.results / (record['key'] + '.json'))
        native = result['native']
        assert result['provider_inference_requests'] == 0 and result['runtime_authority'] is False
        for filename, expected in result['probe']['input_hashes'].items():
            assert sha256(Path(filename).read_bytes()).hexdigest() == expected, filename
        for filename, expected in result['probe']['harness_code_binding'].items():
            actual = sha256((ROOT / 'pipeline_v2/experiments/cm4_q43c_evidence_retention' / filename).read_bytes()).hexdigest()
            if actual != expected:
                # This additional script was completed while matrix probes
                # inventoried directory files. Primary core/worker do not import
                # it; the separate edge run binds its final version explicitly.
                assert filename == 'edge.py', filename
                nonexecuted_binding_differences.append(dict(case=record['case'], arm=record['arm'],
                    file=filename, observed_digest=expected, final_digest=actual,
                    classification='DIRECTORY_INVENTORY_ONLY_NOT_LOADED_BY_PRIMARY'))
        directory = Path(spec['fixture_root']) / 'native_fixture'
        if record['eligible']:
            paired.setdefault(record['case'], {})[record['arm']] = (spec, result)
            baseline = read(directory / 'BASELINE_PREPARED.json')
            assert baseline['input_tokens'] == control[record['case']]['baseline_tokens']
        if native['status'] == 'NATIVE_HTTP_MOCK_COMMITTED':
            before = read(directory / 'BASELINE_PREPARED.json')
            after = read(directory / 'NEXT_PREPARED.json')
            assert native['baseline_payload_sha256'] == native['baseline_expected_payload_sha256']
            assert native['http_mock_calls'] == 2 and native['real_network_calls'] == native['blocked_network_attempts'] == 0
            assert native['native_receipt_status'] == 'success'
            assert native['delivery'] == 'VERIFIED_ISOLATED_NATIVE_RECEIVED_RESPONSE_AND_BOUND_COVERAGE'
            assert all(v.startswith('REJECTED') for v in native['negative_checks'].values())
            contract = native['native_retention_contract_checks']
            if 'valid_control' in contract:
                assert contract['valid_control'] == 'ACCEPTED'
                assert all(v.startswith('REJECTED') for k, v in contract.items() if k != 'valid_control')
            else:
                assert contract['status'] == 'UNKNOWN_NO_RECEIVED_CURRENT_QUERY_REF'
            if record['arm'] == 'B_Q43B':
                assert after['input_tokens'] == control[record['case']]['next_request_tokens']
            if record['arm'] == 'C_RETAIN':
                assert compare(before['manifest']['excerpts'], after['manifest']['excerpts'])['preserved']
                assert native['protected_evidence_status'] == 'ALL_REQUIRED_SOURCE_BYTES_PRESERVED'
            receipts = [read(directory / name) for name in ('MODELED_READ_RECEIPT.json', 'NEXT_REQUEST_RECEIPT.json')]
            with closing(sqlite3.connect((directory / 'native/events.sqlite3').resolve().as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
                events = [dict(json.loads(text), seq=seq) for seq, text in db.execute('SELECT seq,record FROM events WHERE seq>=? ORDER BY seq', (result['q43_control']['scope']['cutoff_seq'],))]
            assert [e['kind'] for e in events] == ['request_admitted', 'request_result', 'action_started', 'action_result']*2
            for receipt, prepared in zip(receipts, (before, after)):
                assert receipt['metadata']['request_id'] == receipt['request_id']
                assert receipt['input_tokens'] == prepared['input_tokens']
                assert any(e['kind']=='request_result' and e['request_id']==receipt['request_id'] and e['status']=='success' and e['received_response'] is True for e in events)
            trace = read(Path(spec['fixture_root']) / 'RETENTION_TRACE.json')
            assert any(e['stage'] == 'compile_view_pre_fit' for e in trace)
            assert any(e['stage'] == '_fit_review_payload_entry' for e in trace)
            assert native['experimental_wrapper_sha256'] == sha256((ROOT / 'pipeline_v2/experiments/cm4_q43c_evidence_retention/worker.py').read_bytes()).hexdigest()
        elif native['status'] in ('NOT_APPLICABLE_SYNTHETIC_FIXTURE', 'NOT_ATTEMPTED_NO_AUTHORIZED_OFFER'):
            assert native.get('http_mock_calls', 0) == 0
        elif record['eligible'] and record['arm'] in ('B_Q43B', 'C_RETAIN'):
            raise AssertionError('Native lifecycle incomplete; cannot certify comparison: ' + record['key'] + ': ' + native['status'])
        cases.append(dict(case=record['case'], arm=record['arm'], native_status=native['status'], checked=True))
    for case, arms in paired.items():
        assert set(arms) == {'A_ORIGINAL', 'B_Q43B', 'C_RETAIN', 'D_REUSE'}
        specimens = [read(Path(s['fixture_root'])/'native_fixture/BASELINE_PREPARED.json') for s, _ in arms.values()]
        assert all(p['payload'] == specimens[0]['payload'] and p['manifest']['schema'] == specimens[0]['manifest']['schema'] for p in specimens)
        assert arms['D_REUSE'][1]['native']['direct_reuse']['available'] is False
    assert len(cases) == 26
    output.write_text(json.dumps(dict(status='PASS', rows=cases, input_hashes_unchanged=len(hashes),
                                      paired_original_payloads_equal=True,
                                      nonexecuted_binding_differences=nonexecuted_binding_differences,
                                      scope='ISOLATED_COUNTERFACTUAL_FIXTURES_NOT_RUNTIME_INTEGRATION'), indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(rows=len(cases), hashes=len(hashes), status='PASS')))


if __name__ == '__main__':
    main()
