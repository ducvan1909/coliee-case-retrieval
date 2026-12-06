"""Read-only acceptance of saved 4B results; no Modal imports or RPC."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from pipeline_v2.experiments.cm4_reranker_compare.core import read, write, validate_input, ranked, digest
from pipeline_v2.experiments.cm4_reranker_compare.cli import evaluate, inspect_valid

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'pipeline_v2/reviews/cm4_reranker_compare_20261206'
HERE = Path(__file__).resolve().parent


def main():
    payload = read(SOURCE / 'input.json')
    requests = validate_input(payload)
    by_id = {r['id']: r for r in requests}
    execution = SOURCE / 'execution'
    manifest = read(execution / 'manifest.json')
    inspector = read(execution / 'inspect-receipt.json')
    smoke = inspect_valid(inspector, payload)
    plan = read(execution / 'plan.json')
    complete = read(execution / 'complete.json')
    assert complete == {'status': 'COMPLETE', 'score_calls': 24, 'inspect_calls': 1,
                        'input_binding': payload['binding']}
    pins = read(SOURCE / 'READY.json')['pins']
    for name, pin in pins.items():
        assert sha256((ROOT / name).read_bytes()).hexdigest() == pin, name
    calls, parity, scoremap = [], [], {}
    counters = {}
    for suffix in ('admission', 'submission', 'receipt', 'client'):
        counters[suffix] = len(list(execution.glob('*-' + suffix + '.json')))
        assert counters[suffix] == 25
    assert not list(execution.glob('*-error.json'))
    for label in ['inspect'] + [c['label'] for c in plan]:
        admission, submission, receipt = [read(execution / f'{label}-{suffix}.json')
                                         for suffix in ('admission', 'submission', 'receipt')]
        assert admission['binding'] == submission['binding']
        assert admission['label'] == submission['label'] == label
        assert receipt['status'] == 'success'
        calls.append(submission['call_id'])
    assert len(set(calls)) == 25
    for cell in plan:
        request = by_id[cell['request_id']]
        receipt = read(execution / f'{cell["label"]}-receipt.json')
        if cell['arm'] == 'baseline':
            difference = max(abs(x-y) for x,y in zip(request['baseline_scores'], receipt['scores']))
            assert difference == 0
            parity.append({'request_id': request['id'], 'max_abs_score_difference': difference})
        else:
            assert receipt['pair_tokens'] == inspector['pair_tokens'][request['id']]
            scoremap[request['id']] = receipt['scores']
    gold_path = ROOT / 'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    with tempfile.TemporaryDirectory() as directory:
        for name, labels in [('evaluation', None), ('evaluation-labeled', SOURCE / 'labels.json')]:
            out = Path(directory) / name
            evaluate(payload, execution, gold_path, out, labels)
            for file in ('comparison.json', 'blinded_review.json'):
                assert read(out / file) == read(SOURCE / name / file), f'Recompute mismatch {name}/{file}'
    labels = read(SOURCE / 'labels.json')
    metrics, per_query = {}, []
    for arm in ('baseline', '4b'):
        counts = Counter()
        reciprocal = []
        for request in requests:
            scores = request['baseline_scores'] if arm == 'baseline' else scoremap[request['id']]
            order = ranked(request, scores)[:10]
            values = [labels.get(digest([request['id'], request['passages'][i]['hit_ref']])) for i in order]
            counts.update('T' if v is True else 'F' if v is False else 'U' for v in values)
            reciprocal.append(next((1/n for n,v in enumerate(values, 1) if v is True), 0))
            if arm == 'baseline':
                per_query.append({'request_id': request['id'], 'baseline_positive': sum(v is True for v in values)})
            else:
                row = next(x for x in per_query if x['request_id'] == request['id'])
                row['4b_positive'] = sum(v is True for v in values)
        metrics[arm] = {**counts, 'p10_floor': counts['T']/220, 'mrr10_floor': sum(reciprocal)/22}
    telemetry = {}
    for arm in ('baseline', '4b'):
        cells = [c for c in plan if c['arm'] == arm]
        receipts = [read(execution / f'{c["label"]}-receipt.json') for c in cells]
        telemetry[arm] = {'requests': len(cells), 'input_tokens': sum(r['input_tokens'] for r in receipts),
            'score_seconds': sum(r['score_seconds'] for r in receipts),
            'client_seconds': sum(read(execution / f'{c["label"]}-client.json')['elapsed_seconds'] for c in cells),
            'peak_allocated_gib': max(r['peak_allocated_bytes'] for r in receipts)/1024**3,
            'peak_reserved_gib': max(r['peak_reserved_bytes'] for r in receipts)/1024**3,
            'container_ids': sorted({r['container_id'] for r in receipts})}
    matched = []
    for key in smoke:
        cells = {c['arm']: c for c in plan if c['request_id'] == key}
        times = {arm: read(execution / f'{cell["label"]}-receipt.json')['score_seconds'] for arm,cell in cells.items()}
        matched.append({'request_id': key, **times, '4b_over_baseline_score_time': times['4b']/times['baseline']})
    result = {'status': 'PASS_SAVED_RUN_VERIFICATION', 'new_provider_calls': 0, 'new_rpc': 0,
        'source_pins_verified': len(pins), 'counts': counters, 'unique_calls': len(calls), 'baseline_parity': parity,
        'reports_recomputed_exact': True, 'metrics_from_AG_labels': metrics, 'per_query': per_query,
        'telemetry': telemetry, 'matched_request_score_times': matched,
        'billing': {'status': 'AG_REPORTED_NOT_INDEPENDENTLY_VERIFIED', 'reported_app_usd': 0.10989479,
                    'reason': 'No raw billing report found in supplied local artifacts'},
        'label_auditability': '344 booleans and2omissions; no per-item reasons or proof of blind chronology',
        'source_artifacts_sha256': {str(p.relative_to(ROOT)).replace('\\','/'): sha256(p.read_bytes()).hexdigest()
             for p in [SOURCE/'labels.json', SOURCE/'input.json', SOURCE/'evaluation-labeled/comparison.json']}}
    write(HERE / 'VALIDATION.json', result)
    print(json.dumps({k:result[k] for k in ('status','unique_calls','metrics_from_AG_labels','matched_request_score_times')}, indent=2))


if __name__ == '__main__':
    main()
