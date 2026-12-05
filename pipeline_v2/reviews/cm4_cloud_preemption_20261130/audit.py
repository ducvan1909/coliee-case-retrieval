"""Audit available gen20/source receipts and clearly label AG-reported gen377."""
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, read_json, digest, write_once
from pipeline_v2.experiments.cm4_modal_runtime.resume import inspect_restored

ROOT = Path(__file__).resolve().parents[3]
REVIEW = Path(__file__).resolve().parent
RUN = ROOT/'cache/cm4-cloud-manifestfix-20261130'
SOURCE = Path('G:/CodexData/codex-home/attachments/d7a1007d-8402-4522-8626-30bd00bff7d5/Pasted text.txt')


def audit():
    plan, config, submission, failure, local_proof = [read_json(RUN/name) for name in
        ('plan-template.json', 'full-launch.json', 'submission.json', 'collect-failure-0001.json', 'source-proof.json')]
    assert plan['target_run_id'] == submission['run_id'] == failure['receipt']['request_id'] == 'cpu-full-20261130-02'
    assert submission['call_id'] == failure['receipt']['call_id'] == 'fc-01M8M648MMYK2SQ1VFP47NGWF1'
    assert failure['receipt']['exception_type'] == 'RuntimeError' and failure['resubmission_authorized'] is False
    assert failure['model_usage'] is None and failure['cpu_usage'] is None
    assert local_proof['status'] == 'PASS_GENUINE_GEN20_LOCAL_SOURCE_PROOF'
    assert local_proof['source_event_count'] == 887 and local_proof['downloaded_bytes'] == 139778745
    manifest_path = ROOT/'cache/cm4-modal-overlay-20261130-manifestfix/manifest.json'
    manifest = read_json(manifest_path)
    assert digest(manifest_path) == plan['manifest_sha256'] == config['manifest_sha256']
    source_work = RUN/'source-proof-input'
    for name, expected in local_proof['proof']['diagnostic_hashes'].items():
        assert digest(contained(source_work, name.replace('\\', '/'))) == expected, name
    # Genuine source DB/raw are now actually available, unlike the prior audit.
    proof = inspect_restored(ROOT, source_work, manifest, config['source_contract'])
    assert proof['source_event_count'] == 887
    assert proof['source_prefix_sha256'] == '8a1515bddeb61d1bb377eeec6e2fa92e1f713d4dd85f1d7c19f431d39904a7ef'
    assert proof['source_events_sha256'] == '90e4a23d6b770597149bd6bbfb42ce84506b8002b9f4fc2b8e1be2c53ad79b81'
    assert proof['controller_baseline']['requests'] == 224
    assert proof['campaign']['known_input_tokens'] == 1637426
    assert proof['campaign']['known_output_tokens'] == 41605
    # Arithmetic below is derived from AG's gen377 report, not a local gen377 DB.
    caps = config['source_contract']['source_controller_budget']
    charged = {'requests': 300, 'actions': 294, 'charged_input_tokens': 1379288, 'charged_output_tokens': 34621}
    remaining = {'requests': caps['max_requests']-charged['requests'],
        'actions': caps['max_actions']-charged['actions'],
        'input_tokens': caps['max_input_tokens']-charged['charged_input_tokens'],
        'total_tokens': caps['max_total_tokens']-charged['charged_input_tokens']-charged['charged_output_tokens']}
    assert remaining == {'requests': 1029, 'actions': 1030, 'input_tokens': 9448461, 'total_tokens': 10662555}
    known_floor = {'input_tokens': 1637426+334817+1497+321803, 'output_tokens': 41605+6197}
    assert known_floor == {'input_tokens': 2295543, 'output_tokens': 47802}
    files = [p for p in RUN.iterdir() if p.is_file()]
    return {'status': 'PASS_AVAILABLE_RECEIPTS_AND_GEN20_PROOF_AUDIT',
        'cpu_call_id': submission['call_id'], 'gen20_genuine_locally_revalidated': True,
        'gen20_source_proof': {'events': proof['source_event_count'], 'prefix_sha256': proof['source_prefix_sha256'],
            'event_db_sha256': proof['source_events_sha256'], 'diagnostic_files': len(proof['diagnostic_hashes'])},
        'gen377_evidence_status': 'AG-reported only; rawgen377 database/blobs not yet in shared workspace',
        'ag_reported': {'checkpoint': 377, 'checkpoint_sha256': 'ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0',
            'checkpoint_files': 1492, 'event_count': 1190, 'controller_completed_new': 75,
            'controller_unknown_new': 1, 'embedding_completed_new': 16, 'reranker_completed_new': 16,
            'wave_seconds': 2284.163, 'embedding_with_lexical_seconds': 1709.407,
            'dense_seconds': 32.112, 'reranker_seconds': 542.573, 'client_collect_seconds': 5261.836,
            'provider_embedding_seconds': 1.223, 'provider_reranker_seconds': 22.663,
            'provider_controller_generate_ms': 793847.285, 'new_cache_used': 0,
            'new_cache_materialized': 16, 'legacy_cache_consumed_total': 4,
            'citation_decisions': 100, 'unresolved_decisions': 89, 'prediction': ['004268.txt']},
        'derived_from_ag': {'remaining_controller_after_unknown_reserve': remaining,
            'remaining_embedding': {'requests': 7, 'input_tokens': 259863},
            'remaining_reranker': {'requests': 8, 'reserved_tokens': 66469888},
            'campaign_known_cost_floor': known_floor, 'charged_controller_slots': 371,
            'charged_embedding_slots': 30, 'charged_reranker_slots': 28},
        'unknown_call': {'request_id': 'ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1',
            'call_id': 'fc-01M8MB3VT4B96TA1X6JNY0T9SQ', 'reserved_input': 6401, 'reserved_output': 1024,
            'resend_authorized': False, 'get_same_call_next': True},
        'historical_unknowns_preserved': ['cjson1 controller', 'dee22 query embedding/reserved69'],
        'cause_scope': 'AG system logs identify Modal CPU preemption; persisted collectfailure observes replacement CPU owner guard.',
        'gpu_queue_scope': 'AG capacity/wait logs suggest L4 allocation dominates wave; waiting sum across concurrent calls is not wall time or billing.',
        'billing_and_peak_ram': None, 'codex_remote_calls': 0, 'production_changed': False,
        'source_hashes': {p.relative_to(ROOT).as_posix(): digest(p) for p in files},
        'ag_report_sha256': digest(SOURCE),
        'next_step': 'read-only observe existing GPU call + export sealed gen377, preserve locks/grants/cache and do not spawn or resume yet'}


if __name__ == '__main__':
    value = audit()
    write_once(REVIEW/'audit.json', value)
    print(json.dumps({k: value[k] for k in ('status', 'gen20_genuine_locally_revalidated', 'derived_from_ag')}, ensure_ascii=False))
