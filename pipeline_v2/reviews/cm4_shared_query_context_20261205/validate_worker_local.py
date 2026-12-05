"""Shared-context configured v2 worker preflight; all provider lookups forbidden.

Adapted from the Qwen3.8 local worker preflight, preserving historical outputs.
"""
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import json
from hashlib import sha256
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def main():
    import modal
    from pipeline_v2.configuration import Configuration, load_configuration
    from pipeline_v2.experiments.cm4_modal_runtime import configured, worker
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest
    from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
    output = Path(__file__).parent
    empty = output/'offline-empty.env'
    empty.write_text('', encoding='utf-8')
    cfg = load_configuration(ROOT, env_file=empty, environ={
        'COLIEE_AUTH_MODE':'sdk_profile', 'MODAL_PROFILE':'ducvan122006'})
    manifest = deepcopy(read_json(ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'))
    manifest['code'] = {n:digest(ROOT/n) for n in sorted(source_closure(ROOT))}
    for n, h in manifest['code'].items():
        manifest['files'][n] = {'sha256':h, 'bytes':(ROOT/n).stat().st_size}
    run_key = sha256(json.dumps(manifest['code'],sort_keys=True).encode()).hexdigest()[:12]
    path = output/('local-manifest-'+run_key+'.json')
    path.write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')
    alt = cfg.snapshot()
    alt['target'].update(workspace='local-alternate-workspace', environment='local-alternate-env')
    for role in alt['target']['apps']:
        alt['target']['apps'][role]['app'] += '-local-test'
        alt['target']['function_ids'][role] = 'fu-local'+role
    alt['policy'].update(max_input_tokens=6000, max_output_tokens=512, pool_limit=7, review_limit=3)
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    original_engine = engine_module.Engine
    class CheckedEngine(original_engine):
        def __init__(self, *args, **kwargs):
            assert kwargs.get('query_source_context_policy') == 'writer_source_v1'
            super().__init__(*args, **kwargs)
    results = {}
    for name, profile in [('qwen38', cfg), ('alternate', Configuration(alt))]:
        started = perf_counter()
        work = output/('actual-worker-'+run_key+'-'+name)
        spec = configured.build_spec(ROOT, manifest, digest(path), work, profile, '053591.txt')
        assert spec['version'] == 'cm4-configured-fresh-v2'
        with patch.object(engine_module, 'Engine', CheckedEngine), \
             patch.object(modal.Cls, 'from_name', side_effect=AssertionError('Forbidden provider lookup')), \
             patch.object(modal.Function, 'from_name', side_effect=AssertionError('Forbidden provider lookup')):
            result = worker.execute(spec, ROOT, work, lambda reason:None, mode='prepare', manifest=manifest)
        assert result['provider_calls'] == 0
        assert result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT'
        assert result['prepared_input_tokens'] <= profile.snapshot()['policy']['max_input_tokens']
        result['local_elapsed_seconds'] = perf_counter()-started
        result['configuration_sha256'] = spec['configuration_sha256']
        result['controller_model'] = spec['model_pin']['model']
        result['controller_revision'] = spec['model_pin']['revision']
        result['workspace'] = spec['configuration']['target']['workspace']
        result['source_code'] = manifest['code']
        results[name] = result
        print(json.dumps({'case':name, 'status':result['status'], 'provider_calls':0,
                          'prepared_input_tokens':result['prepared_input_tokens']}, sort_keys=True), flush=True)
    (output/('actual-worker-'+run_key+'-results.json')).write_text(json.dumps(results, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
