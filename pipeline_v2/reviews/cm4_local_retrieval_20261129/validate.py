"""Summarize recorded local benchmarks and verify historical files stayed intact."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def read(name):
    return json.loads((OUT/name).read_bytes())


def main():
    before = read('baseline_binding.json')
    for rel, expected in {**before['source_before'], **before['gw3_before']}.items():
        assert sha256((ROOT/rel).read_bytes()).hexdigest() == expected, rel
    actual_files = {str(p.relative_to(ROOT)) for p in (ROOT/'cache/gw3').rglob('*') if p.is_file()}
    assert actual_files == set(before['gw3_before'])
    final = read('benchmark_final.json')
    prior = read('benchmark_v1b.json')
    assert final['status'] == prior['status'] == 'PASS'
    adapter = ROOT/'pipeline_v2/full_search/local_fast.py'
    assert sha256(adapter.read_bytes()).hexdigest() == final['adapter_sha256']
    for run in (final, prior):
        assert run['gw3_unchanged'] and run['provider_calls'] == 0
        hashes = {}
        for variant in run['variants']:
            assert variant['status'] == 'PASS' and len(variant['items']) == 4
            for item in variant['items']:
                assert item['parity'] == 'PASS'
                previous = hashes.setdefault(item['item_id'], item['documents_sha256'])
                assert previous == item['documents_sha256']
                assert all(abs(d['actual']-d['expected']) <= 1e-12
                           for d in item['historical_origin_score_jitter'])
    warm_base, warm_fast = prior['variants'][1:]
    validation = {
        'status': 'PASS_LOCAL_EXACT_REPLAY', 'provider_calls': 0, 'new_provider_tokens': 0,
        'historical_gw3_files_unchanged': len(before['gw3_before']),
        'critical_original_sources_unchanged': len(before['source_before']),
        'adapter_sha256': final['adapter_sha256'],
        'final_init_seconds': final['session_initialization_seconds'],
        'final_baseline_phase_seconds': final['variants'][0]['wall_seconds'],
        'final_optimized_phase_seconds': final['variants'][1]['wall_seconds'],
        'prior_warm_baseline_seconds': warm_base['wall_seconds'],
        'prior_warm_optimized_seconds': warm_fast['wall_seconds'],
        'prior_warm_observed_reduction_percent': 100*(1-warm_fast['wall_seconds']/warm_base['wall_seconds']),
        'limits': [
            'Four repeated real queries; not full-case throughput or quality assessment.',
            'OS and Qdrant caches not flushed; final first-baseline vs second-optimized is cache-confounded.',
            'Prior warm comparison is one small paired observation, not a statistical speedup guarantee.',
            'Managed buffer counter is not independently measured process RSS.',
            'Original hybrid hit/order/scores exact; tiny cross-process case-local BM25 origin-score jitter recorded.',
            'Opt-in adapter; frozen scheduler/native runs not switched or resealed.'
        ],
        'local_query_attempts': 25,
        'attempt_accounting': {
            'initial_independent_profile': {'queries':4, 'hybrid_parity':'PASS',
                'preparation':'FAIL first item: missing fallback in initial harness'},
            'benchmark_v1': {'queries':1, 'status':'FAIL historical origin score exact-comparison; narrow tolerance added'},
            'benchmark_v1b': {'queries':12, 'status':'PASS'},
            'benchmark_final': {'queries':8, 'status':'PASS'}
        }
    }
    (OUT/'validation.json').write_text(json.dumps(validation, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(validation, ensure_ascii=False))


if __name__ == '__main__':
    main()
