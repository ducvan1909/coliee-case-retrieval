"""Prepare the actual query case request locally; forbid every provider lookup."""
import argparse
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import json

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once, verified_source_digest

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--configuration-snapshot', type=Path, required=True)
    args = parser.parse_args(argv)
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime import configured, worker
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    manifest = read_json(args.manifest)
    snapshot = read_json(args.configuration_snapshot)
    key = digest(args.manifest)[:12]
    work = OUT / ('actual-worker-' + key)
    if work.exists():
        raise RuntimeError('Worker proof already exists; preserve it and inspect its saved result')
    assert snapshot['target']['workspace'] == 'ducvan122006'
    assert snapshot['models']['controller']['model'] == 'Qwen/Qwen3.8-27B-FP8'
    spec = configured.build_spec(ROOT, manifest, digest(args.manifest), work, snapshot, '053591.txt')
    assert spec['version'] == configured.VERSION == 'cm4-configured-fresh-v2'
    assert spec['options']['query_source_context_policy'] == 'writer_source_v1'
    assert spec['runtime_profile']['retrieval_policy'] == 'retrieval_query_plus_attributed_source_v3'
    assert spec['runtime_profile']['shortlist']['review_hit_limit'] == 10
    assert spec['runtime_profile']['shortlist']['rerank_pool_limit'] == 50
    assert spec['options']['source_query_contract'] == 'cm4-source-bound-v5'
    assert not spec['allow_provider_execution'] and not spec['inherited_parent_state']
    assert (spec['controller_budget']['max_requests'], spec['embedding_budget']['max_requests'],
            spec['reranker_budget']['max_requests']) == (1109, 46, 24)
    for name, pin in manifest['code'].items():
        assert verified_source_digest(ROOT, name, pin, manifest) == pin, name
    actual_engine = engine_module.Engine
    captured = {}
    class CheckedEngine(actual_engine):
        def __init__(self, *pargs, **kwargs):
            assert kwargs['query_source_context_policy'] == 'writer_source_v1'
            captured['engine_policy'] = kwargs['query_source_context_policy']
            super().__init__(*pargs, **kwargs)
        def prepare(self, *pargs, **kwargs):
            value = super().prepare(*pargs, **kwargs)
            if value.get('status') == 'ready':
                captured['first_request'] = deepcopy(value)
            return value
    started = perf_counter()
    with patch.object(engine_module, 'Engine', CheckedEngine), \
         patch.object(modal.Cls, 'from_name', side_effect=AssertionError('Provider lookup forbidden')), \
         patch.object(modal.Function, 'from_name', side_effect=AssertionError('Provider lookup forbidden')):
        result = worker.execute(spec, ROOT, work, lambda reason: None, mode='prepare', manifest=manifest)
    assert result['provider_calls'] == 0 and result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT'
    assert result['inherited_parent_state'] is False and result['old_cache_live_consumer_enabled'] is False
    proof = {'status': 'PASS_ACTUAL_CONFIGURED_V2_QUERY_CASE_PREFLIGHT', 'query_case': '053591.txt',
             'manifest_sha256': digest(args.manifest), 'configuration_sha256': spec['configuration_sha256'],
             'source_code': manifest['code'], 'result': result,
             'first_request': captured.get('first_request'), 'engine_policy': captured['engine_policy'],
             'elapsed_seconds': perf_counter() - started, 'provider_calls': 0,
             'new_fresh_run_from_survey': True, 'legal_quality_claim': False}
    write_once(OUT / ('actual-worker-proof-' + key + '.json'), proof)
    print(json.dumps({'status': proof['status'], 'input_tokens': result['prepared_input_tokens'],
                      'provider_calls': 0, 'engine_policy': proof['engine_policy']}))


if __name__ == '__main__':
    main()
