"""Audit saved CPU receipts against original state without touching Modal or gold."""
from hashlib import sha256
from collections import Counter
import json
from pathlib import Path
import sqlite3

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once
from pipeline_v2.experiments.cm4_modal_runtime.continuation import describe
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding
from pipeline_v2.experiments.context_manager_v2.citation_contract import reduce

ROOT = Path(__file__).resolve().parents[3]
REVIEW = Path(__file__).resolve().parent
LAUNCH = ROOT/'cache/cm4-modal-launch-mount-20261129-201223'
BUNDLE = ROOT/'cache/cm4-modal-overlay-20261129-mountfix'
RELEASE = ROOT/'cache/cm4-mount-owner-release-20261129-201223'
AG_SOURCE = Path('G:/CodexData/codex-home/attachments/be5676a4-497f-41c5-8373-a59b8a8af76d/Pasted text.txt')


def canonical_hash(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def audit():
    manifest_path = BUNDLE/'manifest.json'
    manifest = read_json(manifest_path)
    assert digest(manifest_path) == '188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a'
    record = read_json(LAUNCH/'result.json')
    envelope, receipt = record['result'], record['receipt']
    admission, submission = read_json(LAUNCH/'admission.json'), read_json(LAUNCH/'submission.json')
    result, snapshot = envelope['result'], envelope['snapshot_reuse']
    assert receipt['call_id'] == submission['call_id'] == 'fc-01M8KQ0TN1CTK5MVTTN0FBSBQ7'
    assert receipt['request_id'] == envelope['run_id'] == submission['run_id'] == admission['run_id'] == 'cpu-mount-20261129-201223'
    assert envelope['bundle_id'] == admission['bundle_id'] == submission['bundle_id'] == digest(manifest_path)[:24]
    assert envelope['stage'] == admission['stage'] == submission['stage'] == 'continuation-preflight'
    assert admission['gpu_provider_calls_authorized'] == 0
    assert result['status'] == 'PASS_CLOUD_CONTINUATION_PREFLIGHT'
    assert result['manifest_sha256'] == digest(manifest_path)
    for key in ('provider_calls', 'controller_calls', 'embedding_calls', 'reranker_calls'):
        assert result[key] == 0
    assert result['fresh_case_restart'] is False and result['inherited_parent_state'] is True
    assert result['payload_status'] == 'ready' and result['prepared_input_tokens'] == 4169
    assert result['semantic_quality_assessed'] is False
    expected = describe(ROOT, manifest)
    assert result['seed']['descriptor_sha256'] == canonical_hash(expected)
    assert result['seed']['block'] == expected['block']
    assert result['seed']['status'] == 'SEEDED_WITH_UNKNOWN_QUARANTINED'
    assert result['seed']['inherited_event_count'] == expected['event_count'] == 870
    assert result['seed']['child_quarantine_event_seq'] == 871
    assert result['controller_baseline'] == expected['controller_baseline'] == result['seed']['controller_baseline']
    assert result['controller_ceiling'] == expected['cumulative_controller_budget']
    assert result['campaign_prior'] == manifest['campaign']
    assert snapshot['data_key'] == data_binding(manifest)['data_key']
    assert snapshot['lookup_kind'] in ('legacy_data_match', 'data_key_reference')
    assert snapshot['source_bundle_id'] == '5ac3a7ee7e9d0cf687f34730'
    assert snapshot['source_manifest_sha256'] == digest(ROOT/'cache/cm4-modal-overlay-20261129-diskfix/manifest.json')
    assert snapshot['snapshot_sha256'] == 'd224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7'
    assert snapshot['snapshot_bytes'] == 5054873088
    assert result['cache']['ready_items'] == 4 and result['cache']['current_missing_items'] == 16
    assert result['cache']['blocked_items'] == 1 and result['cache']['cache_reads'] == 0
    assert result['cache']['blocked_refs'][0]['source_need_ref'] == expected['block']['gate_ref']
    assert not any(result['cache']['unknown'].values())
    assert all(x['physical_requests'] == x['known_input_tokens'] == x['known_output_tokens'] == 0
               for x in result['cache']['components'].values())
    # The original ledger/unknown reservation are read-only evidence, not a
    # replacement for downloading/checking the cloud child event database.
    parent = ROOT/expected['parent_events_path']
    with sqlite3.connect(parent.resolve().as_uri()+'?mode=ro', uri=True) as db:
        context = next(json.loads(raw)['cm_context'] for (raw,) in db.execute(
            'SELECT record FROM events ORDER BY seq DESC') if 'cm_context' in json.loads(raw))
    assert result['prediction'] == reduce(context)['prediction'] == ['004268.txt']
    decisions = context['candidate_conclusions']
    decision_rows = [row for query in decisions.values() for row in query.values()]
    relations = dict(Counter(row['citation_relation'] for row in decision_rows))
    assert len(decision_rows) == 69
    assert relations == {'cites_B': 1, 'cites_other': 7, 'unresolved': 61}
    block = expected['block']
    raw = (ROOT/'data/task1_train_files_2026/cases'/block['source_case']).read_bytes()
    assert sha256(raw).hexdigest() == block['source_hash']
    left, right = block['source_span_bytes']
    assert 0 <= left < right <= len(raw)
    ledger = ROOT/block['m3_ledger']
    assert digest(ledger) == block['m3_ledger_sha256']
    with sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro', uri=True) as db:
        attempts = db.execute('SELECT status,tokens,receipt FROM attempts ORDER BY id').fetchall()
    assert attempts == [('started', None, None)]
    old_preview = read_json(ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json')
    for name, expected_hash in old_preview['tracked_files'].items():
        assert digest(ROOT/name) == expected_hash, 'Historical source changed: '+name
    upload = read_json(BUNDLE/'upload.json')
    assert upload['bundle_id'] == envelope['bundle_id'] and upload['archive_upload_bytes'] == 0
    release = read_json(RELEASE/'result.json')
    assert release['status'] == 'RELEASED_EXACT_TERMINAL_FAILURE_OWNER' and release['removed'] is True
    assert release['call_id'] == 'fc-01M8KMGJTV3V0HEYNP7Y3R2JN1' and release['checkpoint_entries'] == 0
    paths = [manifest_path, LAUNCH/'admission.json', LAUNCH/'submission.json', LAUNCH/'result.json',
             RELEASE/'admission.json', RELEASE/'result.json', BUNDLE/'upload.json', parent, ledger]
    return {'status': 'PASS_SAVED_CLOUD_CONTINUATION_RECEIPT_AUDIT',
        'call_id': receipt['call_id'], 'run_id': envelope['run_id'],
        'manifest_sha256': digest(manifest_path), 'provider_calls': 0,
        'input_tokens_new': 0, 'output_tokens_new': 0,
        'prepared_input_tokens': 4169, 'inherited_events': 870, 'quarantine_event_seq': 871,
        'parent_candidate_conclusion_count': len(decision_rows), 'parent_query_count': len(decisions),
        'parent_citation_relations': relations, 'prediction': result['prediction'],
        'controller_baseline': result['controller_baseline'], 'controller_ceiling': result['controller_ceiling'],
        'snapshot_reuse': snapshot, 'cache': result['cache'], 'campaign_prior': result['campaign_prior'],
        'blocked_source': {**block, 'source_span_sha256': sha256(raw[left:right]).hexdigest()},
        'source_hashes': {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
        'ag_source_sha256': digest(AG_SOURCE),
        'ag_reported_timings_seconds': {'deploy': 6.542, 'upload': 10.655,
            'client_collect': 362.483, 'cloud_preflight': 78.003830,
            'prior_failed_client_collect': 130.985},
        'timing_scope': 'client_collect is wall time, not CPU seconds or GPU runtime; AG-reported timings are not separately fetched logs',
        'cloud_checkpoint_and_snapshot_index': 'AG-reported; raw cloud files not fetched independently by Codex',
        'postrun_tasks_containers_owner': 'AG-reported all empty/zero; not independently fetched by Codex',
        'cloud_child_ledger_prefix': 'worker receipt proof matches original descriptor; cloud child DB not independently downloaded',
        'billing_and_peak_ram': None, 'semantic_quality_assessed': False,
        'gpu_scheduler_speed_measured': False, 'codex_remote_calls': 0,
        'next_step': 'proposed bounded native smoke4 using same cloud checkpoint; not submitted/authorized by this audit'}


if __name__ == '__main__':
    value = audit()
    write_once(REVIEW/'audit-final.json', value)
    print(json.dumps({k: value[k] for k in ('status', 'call_id', 'prepared_input_tokens',
        'inherited_events', 'parent_candidate_conclusion_count', 'provider_calls')}, ensure_ascii=False))
