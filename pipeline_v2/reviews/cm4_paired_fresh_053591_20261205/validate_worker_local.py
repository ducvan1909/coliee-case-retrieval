"""Actual configured coordinator gate -> isolated worker prepare, with no network."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if '--spec' in sys.argv:
    sys.path.insert(0, str(ROOT))

from copy import deepcopy
import json
from time import perf_counter
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once

OUT = Path(__file__).resolve().parent


def isolated_child():
    import modal
    import socket
    from pipeline_v2.experiments.cm4_modal_runtime.worker import main as worker_main
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    spec_path = Path(sys.argv[sys.argv.index('--spec') + 1])
    spec = read_json(spec_path)
    captured = {}
    actual = engine_module.Engine

    class CheckedEngine(actual):
        def __init__(self, *args, **kwargs):
            assert kwargs['evidence_continuity_policy'] == 'paired_source_v1'
            assert kwargs['query_source_context_policy'] == 'writer_source_v1'
            assert kwargs['input_policy'].evidence_continuity_policy == 'paired_source_v1'
            super().__init__(*args, **kwargs)
            assert self.loop_guard_mode == 'warn'
            assert self.state().usage()['requests'] == 0
            captured.update(engine_policy=self.evidence_continuity_policy,
                            writer_policy=self.query_source_context_policy,
                            input_policy_fingerprint=self.input_policy.fingerprint,
                            loop_guard_mode=self.loop_guard_mode)

        def prepare(self, *args, **kwargs):
            value = super().prepare(*args, **kwargs)
            if value.get('status') == 'ready':
                captured['prepared_tokens'] = value['input_tokens']
                captured['first_request'] = deepcopy(value)
            return value

    with patch.object(engine_module, 'Engine', CheckedEngine), \
         patch.object(modal.Cls, 'from_name', side_effect=AssertionError('No provider lookup')), \
         patch.object(modal.Function, 'from_name', side_effect=AssertionError('No provider lookup')), \
         patch.object(modal.FunctionCall, 'from_id', side_effect=AssertionError('No provider collection')), \
         patch.object(socket.socket, 'connect', side_effect=AssertionError('No network')):
        worker_main()
    write_once(Path(spec['workdir']) / 'engine-attestation.json', captured)


def main():
    from pipeline_v2.experiments.cm4_modal_runtime import configured, runtime
    plan = read_json(OUT / 'PREPARATION.json')
    manifest_path = ROOT / plan['manifest']['path']
    manifest = read_json(manifest_path)
    work = OUT / ('native-preflight-' + plan['bundle_id'])
    work.mkdir()
    spec = configured.build_spec(ROOT, manifest, digest(manifest_path), work, plan['configuration'], '053591.txt')
    assert spec['version'] == 'cm4-configured-fresh-v3'
    assert spec['options']['evidence_continuity_policy'] == 'paired_source_v1'
    assert spec['options']['query_source_context_policy'] == 'writer_source_v1'
    assert not spec['inherited_parent_state'] and not spec['old_cache_live_consumer_enabled']
    assert not spec['allow_provider_execution']
    assert (spec['controller_budget']['max_requests'], spec['embedding_budget']['max_requests'],
            spec['reranker_budget']['max_requests']) == (1109, 46, 24)
    path = work / 'configured-spec.json'
    write_once(path, spec)
    checkpoints = []
    started = perf_counter()
    result = runtime.run_native(ROOT, manifest_path, path, work,
        lambda reason, **kw: checkpoints.append({'reason': reason, **kw}), mode='prepare',
        max_new_controller_calls=1109, allow_materialization=False,
        worker_entrypoint=Path(__file__).resolve())
    assert result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT' and result['provider_calls'] == 0
    attestation = read_json(work / 'engine-attestation.json')
    assert 0 < attestation['prepared_tokens'] <= 8500
    assert not (work / 'preflight.json').exists() and not (work / 'recorded.json').exists()
    value = {'status': 'PASS_ACTUAL_CONFIGURED_V3_NATIVE_WORKER_PREPARE',
        'manifest_sha256': digest(manifest_path), 'spec_sha256': digest(path),
        'configuration_sha256': spec['configuration_sha256'], 'result': result,
        'attestation': attestation, 'checkpoints': checkpoints,
        'elapsed_seconds': perf_counter() - started, 'provider_calls': 0,
        'network_forbidden_in_isolated_child': True, 'legacy_gate_files_absent': True,
        'new_fresh_run_from_survey': True, 'source_code': manifest['code'], 'legal_quality_claim': False}
    write_once(OUT / 'ACTUAL_NATIVE_PREFLIGHT.json', value)
    print(json.dumps({'status': value['status'], 'input_tokens': attestation['prepared_tokens'],
                      'provider_calls': 0, 'elapsed_seconds': value['elapsed_seconds']}))


if __name__ == '__main__':
    isolated_child() if '--spec' in sys.argv else main()
