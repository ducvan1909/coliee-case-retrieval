"""Actual configured v3 worker preparation; provider lookups are forbidden."""
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import json

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime import configured, worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    import modal
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    snapshot = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env').snapshot()
    manifest = deepcopy(read_json(ROOT / 'cache/cm4-modal-bundle-20261129-131326/manifest.json'))
    manifest['code'] = {name: digest(ROOT / name) for name in sorted(source_closure(ROOT))}
    for name, pin in manifest['code'].items():
        manifest['files'][name] = {'sha256': pin, 'bytes': (ROOT / name).stat().st_size}
    from pipeline_v2.agent_harness.contracts import fingerprint
    key = fingerprint(manifest['code'])[:12]
    manifest_path = OUT / ('local-manifest-' + key + '.json')
    write_once(manifest_path, manifest)
    work = OUT / ('actual-worker-' + key)
    spec = configured.build_spec(ROOT, manifest, digest(manifest_path), work, snapshot, '053591.txt')
    assert spec['version'] == configured.VERSION == 'cm4-configured-fresh-v3'
    assert spec['options']['evidence_continuity_policy'] == 'paired_source_v1'
    assert spec['options']['query_source_context_policy'] == 'writer_source_v1'
    assert spec['options'].get('loop_guard_mode', 'warn') == 'warn'
    actual = engine_module.Engine
    captured = {}
    class CheckedEngine(actual):
        def __init__(self, *args, **kwargs):
            assert kwargs['evidence_continuity_policy'] == 'paired_source_v1'
            assert kwargs['input_policy'].evidence_continuity_policy == 'paired_source_v1'
            super().__init__(*args, **kwargs)
        def prepare(self, *args, **kwargs):
            value = super().prepare(*args, **kwargs)
            if value.get('status') == 'ready':
                captured['first_request'] = value
            return value
    started = perf_counter()
    with patch.object(engine_module, 'Engine', CheckedEngine), \
         patch.object(modal.Cls, 'from_name', side_effect=AssertionError('Provider lookup forbidden')), \
         patch.object(modal.Function, 'from_name', side_effect=AssertionError('Provider lookup forbidden')):
        result = worker.execute(spec, ROOT, work, lambda reason: None, mode='prepare', manifest=manifest)
    assert result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT' and result['provider_calls'] == 0
    assert result['inherited_parent_state'] is False and result['prediction'] == []
    proof = {'status': 'PASS_ACTUAL_CONFIGURED_V3_PREPARE', 'source_code': manifest['code'],
             'manifest_sha256': digest(manifest_path), 'configuration_sha256': spec['configuration_sha256'],
             'spec_version': spec['version'], 'result': result, **captured,
             'elapsed_seconds': perf_counter() - started, 'provider_calls': 0,
             'loop_guard_mode': 'warn', 'auto_candidate_transition_added': False,
             'legal_quality_claim': False}
    write_once(OUT / ('ACTUAL_WORKER_' + key + '.json'), proof)
    print(json.dumps({'status': proof['status'], 'input_tokens': result['prepared_input_tokens'],
                      'provider_calls': 0, 'spec_version': spec['version']}))


if __name__ == '__main__':
    main()
