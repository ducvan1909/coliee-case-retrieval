"""Audit saved native smoke receipts, deltas and immutable original artifacts."""
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once

ROOT = Path(__file__).resolve().parents[3]
REVIEW = Path(__file__).resolve().parent
RUN = ROOT/'cache/cm4-cloud-native-smoke4-20261129'
SOURCE = Path('G:/CodexData/codex-home/attachments/54baa783-73e3-4abb-a66e-abf647755455/Pasted text.txt')


def audit():
    record = read_json(RUN/'result.json')
    envelope, receipt, scope = record['result'], record['receipt'], record['scope']
    result = envelope['result']
    plan, admission, submission = [read_json(RUN/name) for name in
        ('plan.json', 'admission.json', 'submission.json')]
    config, upload = read_json(RUN/'launch-config.json'), read_json(RUN/'config-upload.json')
    assert scope == plan['scope'] == admission['scope'] == submission['scope'] == {
        'controller_max_calls': 4, 'embedding_max_calls': 0, 'reranker_max_calls': 0,
        'materialization': False, 'automatic_retry': False}
    assert receipt['call_id'] == submission['call_id'] == 'fc-01M8KTP75ZAS3FPHCG8SQH2TGE'
    assert envelope['run_id'] == receipt['request_id'] == plan['run_id'] == 'cpu-mount-20261129-201223'
    assert envelope['bundle_id'] == plan['bundle_id'] == '188d41bd41447fa4647d689a'
    assert envelope['stage'] == submission['stage'] == admission['stage'] == 'native'
    assert config['fresh_case_restart_authorized'] is False and config['allow_provider_execution'] is True
    assert digest(RUN/'launch-config.json') == plan['config_sha256'] == upload['config_sha256']
    assert upload['inference_calls'] == 0
    manifest_path = ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json'
    manifest = read_json(manifest_path)
    assert digest(manifest_path) == plan['manifest_sha256'] == config['manifest_sha256']
    assert result['status'] == 'partial' and result['error'] is None
    assert not result['whole_case_complete'] and not result['safe_to_resume'] and not result['fresh_case_restart']
    assert result['inherited_parent_state'] and result['historical_unknowns_preserved']
    before, after, delta = result['controller_baseline'], result['components']['controller'], result['new_controller']
    assert (before['requests'], before['actions']) == (220, 215)
    assert (after['requests'], after['actions']) == (224, 219)
    assert delta['requests'] == delta['actions'] == 4
    for name in ('requests', 'actions', 'reported_input_tokens', 'reported_output_tokens', 'reported_provider_latency_ms'):
        assert isclose(after[name]-before[name], delta[name], rel_tol=1e-12, abs_tol=1e-7), name
    assert delta['reported_input_tokens'] == 14993 and delta['reported_output_tokens'] == 269
    for name in ('unknown_receipts', 'unknown_input_token_requests', 'unknown_output_token_requests',
                 'unknown_provider_latency_requests'):
        assert before[name] == after[name] == 0
    assert before['unknown_tool_elapsed_calls'] == after['unknown_tool_elapsed_calls'] == 1
    assert after['tool_calls']-before['tool_calls'] == 1
    cache = result['cache']
    assert cache['cache_reads'] == 1 and cache['ready_items'] == 3
    assert cache['current_missing_items'] == 16 and cache['blocked_items'] == 1
    assert cache['blocked_refs'][0]['source_need_ref'] == 'gate-35631fd644567d2993ffe86e'
    for helper in cache['components'].values():
        assert helper['physical_requests'] == helper['logical_items'] == helper['known_input_tokens'] == helper['known_output_tokens'] == 0
        assert helper['unknown_calls'] == 0
    reconcile = cache['reconciliation'][0]
    assert reconcile['materialized'] == 4 and reconcile['consumed_from_matching_native_receipts'] == 1
    assert reconcile['materialized_not_yet_consumed'] == 3 and not reconcile['ambiguous_receipt_matches']
    assert result['components']['embedding']['embedding_reservations'] == 0
    assert result['components']['reranker']['admitted'] == 0
    assert result['campaign_prior'] == manifest['campaign']
    assert result['new_known_cost_floor'] == {'input_tokens': 14993, 'output_tokens': 269}
    assert result['campaign_known_cost_floor'] == {'input_tokens': 1637426, 'output_tokens': 41605}
    for kind in ('input_tokens', 'output_tokens'):
        assert result['campaign_known_cost_floor'][kind] == manifest['campaign']['known_'+kind]+result['new_known_cost_floor'][kind]
    assert all(value is None for value in result['campaign_cost'].values())
    assert result['prediction'] == ['004268.txt']
    preview = read_json(ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json')
    for name, expected in preview['tracked_files'].items():
        assert digest(ROOT/name) == expected, 'Historical input changed: '+name
    for name, expected in manifest['code'].items():
        assert digest(ROOT/name) == expected, 'Production code changed: '+name
    preflight = read_json(ROOT/'cache/cm4-modal-launch-mount-20261129-201223/result.json')['result']
    for key in ('data_key', 'snapshot_sha256', 'snapshot_bytes', 'source_bundle_id', 'source_manifest_sha256'):
        assert envelope['snapshot_reuse'][key] == preflight['snapshot_reuse'][key]
    assert envelope['snapshot_reuse']['lookup_kind'] == 'data_key_reference'
    paths = sorted(p for p in RUN.iterdir() if p.is_file())
    return {'status': 'PASS_SAVED_NATIVE_SMOKE4_RECEIPT_AUDIT', 'call_id': receipt['call_id'],
        'run_id': envelope['run_id'], 'new_controller': delta, 'cache': cache,
        'new_known_cost_floor': result['new_known_cost_floor'],
        'campaign_known_cost_floor': result['campaign_known_cost_floor'],
        'historical_unknowns_preserved': True, 'new_controller_unknown_receipts': 0,
        'fresh_case_restart': False, 'whole_case_complete': False, 'safe_to_resume': False,
        'controller_transport_delta_ms': after['observed_transport_elapsed_ms']-before['observed_transport_elapsed_ms'],
        'tool_elapsed_delta_ms': after['observed_tool_elapsed_ms']-before['observed_tool_elapsed_ms'],
        'snapshot_reuse': envelope['snapshot_reuse'],
        'source_hashes': {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
        'ag_source_sha256': digest(SOURCE),
        'ag_reported': {'client_collect_seconds': 558.318, 'controller_startup_seconds': 165.784,
            'compile_context_seconds': 18.970, 'remote_wait_trace_seconds': 261.103,
            'receipt_persistence_seconds': 18.071, 'action_seconds': 0.574,
            'progress_guard_transition_seconds': 0.11, 'scope_close_seconds': 5.688,
            'startup_prefix_replay_seconds': 48.840, 'cloud_events': 887,
            'cloud_citation_decisions': 70, 'new_unresolved_citation_decisions': 1,
            'new_effects_with_receipts': 4, 'cloud_checkpoint_generation': 20},
        'timing_corrections': [
            'Provider latency is Python generate() wall time including host/SamplingParams/structured generation, not CUDA-event pure GPU time.',
            'controller_remote_wait includes EffectJournal admission/submission/returned synchronous checkpoints. Residual is not isolated queue or network time.',
            'Trace remote_wait and cumulative transport timers cover slightly different spans; do not combine as disjoint measurements.',
            'Startup and overlapping stage totals are not a GPU utilization or billing measurement.'],
        'unavailable_in_shared_workspace': ['cloud child events.sqlite3', 'native raw_requests and effect files',
            'trace.jsonl and raw generation20 checkpoint manifest', 'postrun owner/grant/task/container receipts'],
        'evidence_limit': 'Those files/logs were inspected by AG per pasted report; local receipt arithmetic and original source hashes independently checked here.',
        'billing_and_peak_ram': None, 'codex_provider_calls': 0, 'production_changed': False,
        'next': 'No repeated smoke. Before full run, implement audited continuation from cloud seq887 and enable bounded materialization without resetting grant/budget.'}


if __name__ == '__main__':
    value = audit()
    write_once(REVIEW/'audit.json', value)
    print(json.dumps({k: value[k] for k in ('status', 'call_id', 'new_controller',
        'new_known_cost_floor', 'controller_transport_delta_ms', 'tool_elapsed_delta_ms')}, ensure_ascii=False))
