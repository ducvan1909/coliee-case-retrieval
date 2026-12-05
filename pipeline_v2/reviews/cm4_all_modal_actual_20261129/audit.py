"""Audit saved cloud receipts and local source provenance. No remote calls."""
from hashlib import sha256
import json
from pathlib import Path
from contextlib import closing
import sqlite3

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_gpu_schedule import storage
from pipeline_v2.experiments.cm4_gpu_schedule.cli import inventory
from pipeline_v2.experiments.cm4_gpu_schedule.runner import sample_items
from pipeline_v2.experiments.context_manager_v2.citation_contract import reduce

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LAUNCH = ROOT/'cache/cm4-modal-launch-diskfix-20261129-144108'
OVERLAY = ROOT/'cache/cm4-modal-overlay-20261129-diskfix'


def read(path):
    return json.loads(Path(path).read_bytes())


def save(name, value):
    (OUT/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    before = inventory(ROOT/'cache/gw3')
    launch_before = inventory(LAUNCH)
    admission = read(LAUNCH/'admission.json')
    submission = read(LAUNCH/'submission.json')
    received = read(LAUNCH/'result.json')
    upload = read(OVERLAY/'upload.json')
    manifest = read(OVERLAY/'manifest.json')
    deployed = received['result']
    report = deployed['result']
    manifest_hash = storage.digest(OVERLAY/'manifest.json')
    assert manifest_hash == upload['manifest_sha256'] == report['manifest_sha256']
    assert manifest_hash[:24] == admission['bundle_id'] == submission['bundle_id'] == deployed['bundle_id'] == upload['bundle_id']
    assert submission['call_id'] == received['receipt']['call_id'] == 'fc-01M8K40BH4KX76AAX9TQFV9QVW'
    assert submission['run_id'] == admission['run_id'] == deployed['run_id'] == received['receipt']['request_id']
    assert deployed['stage'] == admission['stage'] == submission['stage'] == 'rehearsal'
    assert admission['gpu_provider_calls_authorized'] == report['provider_calls'] == report['source_mutations'] == 0
    assert report['status'] == 'PASS_CLOUD_RECORDED' and not report['old_cache_live_consumer_enabled']
    assert deployed['local_machine_needed_for_compute'] is False
    for relative in ('pipeline_v2/experiments/cm4_modal_runtime/runtime.py',
                     'pipeline_v2/deployments/modal_cm4_runtime/app.py',
                     'pipeline_v2/deployments/modal_cm4_runtime/qdrant_service.py'):
        assert storage.digest(ROOT/relative) == manifest['files'][relative]['sha256']
    plan = storage.read(ROOT/'cache/gw3/plan.json')
    expected = sample_items(plan['items'], 4)
    assert [x['item_id'] for x in report['items']] == [x['item_id'] for x in expected]
    raw_sources = {}
    provenance = []
    query_provenance = []
    for cloud, item in zip(report['items'], expected):
        assert cloud['status'] == 'PASS' and not cloud['numerical_differences']
        base = ROOT/'cache/gw3/items'/item['item_id'][:16]
        prepared = storage.read(base/'prepared.json')
        vector = storage.read(base/'vector.json')
        need = item['action']['args']['_m6_need']
        query_source = need['a_sources'][0]
        query_raw = (ROOT/'data/task1_train_files_2026/cases'/query_source['case_id']).read_bytes()
        assert sha256(query_raw).hexdigest() == query_source['source_hash']
        start, end = need['a_anchor']['span_bytes']
        assert query_raw[start:end].decode('utf-8') == need['a_anchor']['text']
        assert need['source_query_text'] == item['query']
        assert sha256(item['query'].encode()).hexdigest() == need['source_query_sha256']
        for support in need['a_supports']:
            assert support['source_hash'] == query_source['source_hash'] and support['case_id'] == query_source['case_id']
            a, b = support['span_bytes']
            assert query_raw[a:b].decode('utf-8') == support['text']
        query_provenance.append({'item_id': item['item_id'], 'query_source': query_source,
            'anchor_span_bytes': [start, end], 'source_query_sha256': need['source_query_sha256'],
            'supports': [{k:s[k] for k in ('case_id', 'source_hash', 'role', 'span_bytes')}
                         for s in need['a_supports']]})
        assert cloud['documents_sha256'] == sha256(storage.encode(prepared['documents'])).hexdigest()
        assert cloud['projected_raw_path']['old'] == vector['raw_result_path']
        suffix = Path(vector['raw_result_path']).relative_to(ROOT).as_posix()
        assert cloud['projected_raw_path']['new'].endswith('/root/'+suffix)
        assert storage.digest(Path(vector['raw_result_path'])) == vector['raw_result_sha256']
        assert len(prepared['passages']) == len(prepared['documents'])
        for passage, text in zip(prepared['passages'], prepared['documents']):
            case = passage['case_id']
            if case not in raw_sources:
                raw_sources[case] = (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
            raw = raw_sources[case]
            assert sha256(raw).hexdigest() == passage['source_hash']
            start, end = passage['span_bytes']
            assert raw[start:end].decode('utf-8') == text
            provenance.append({'item_id': item['item_id'], 'case_id': case,
                'source_hash': passage['source_hash'], 'span_bytes': [start, end],
                'passage_text_sha256': sha256(raw[start:end]).hexdigest(),
                'hit_ref': passage['hit_ref']})
    spec = read(next((ROOT/'cache/c3full/jobs').glob('*/spec.json')))
    events = Ledger(Path(spec['job_dir'])/'session').read()
    context = next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    summary = reduce(context)
    assert len(events) == 870 and events[-1]['kind'] == 'action_started'
    assert summary['citation_decisions'] == 69 and summary['prediction'] == ['004268.txt']
    unknown_ledger = ROOT/'pipeline_v2/artifacts/m3_full_search_runtime_v1/dee22e95cb2544cf84323d88ecb2a2ae/ledger.sqlite3'
    with closing(sqlite3.connect(unknown_ledger.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        unknown = db.execute('SELECT status,tokens,receipt FROM attempts').fetchall()
    assert unknown == [('started', None, None)]
    timing_keys = ('dense_query_seconds', 'dense_validation_seconds', 'query_vector_seconds',
                   'dense_readiness_seconds', 'total_seconds')
    sums = {key: sum(x['timings'][key] for x in report['items']) for key in timing_keys}
    assert inventory(ROOT/'cache/gw3') == before and inventory(LAUNCH) == launch_before
    value = {'status': 'PASS_SAVED_CLOUD_REPLAY_RECEIPT_AND_SOURCE_AUDIT',
        'codex_remote_calls': 0, 'new_model_calls': 0, 'new_model_tokens': 0,
        'bundle_id': deployed['bundle_id'], 'manifest_sha256': manifest_hash,
        'call_id': submission['call_id'], 'run_id': deployed['run_id'],
        'replay_status': report['status'], 'replay_items': 4,
        'passages_checked': len(provenance), 'unique_sources_checked': len(raw_sources),
        'gw3_files_unchanged': len(before), 'launch_files_unchanged': len(launch_before),
        'old_native_events': len(events), 'old_native_summary': summary,
        'old_m3_embedding_unknown': unknown, 'old_cache_live_consumer_enabled': False,
        'replay_elapsed_seconds': report['elapsed_seconds'], 'query_stage_sums': sums,
        'replay_other_seconds': report['elapsed_seconds']-sums['total_seconds'],
        'bm25_note': 'Prepared lexical results reused from gw3. BM25 timing fields are historical, not new cloud measurements.',
        'numerical_note': 'No reported dense tolerance differences; historical case-local BM25 origin jitter <=1e-12 is normalized by the tested gate and is not included in that list.',
        'cloud_snapshot_raw_receipt': 'Not independently downloaded in this audit; use AG report and successful stage control flow.',
        'billing_cpu_seconds_peak_ram': None,
        'campaign_prior_known_floor': manifest['campaign'],
        'limits': ['Retrieval replay only; not fresh end-to-end native/model/quality validation.',
                   'Initialization/setup and OS/cache state differ from local benchmark; no paired speedup claim.',
                   'GPU allocation/idle scheduling is not measured by a zero-model CPU rehearsal.']}
    save('source_provenance.json', provenance)
    save('query_provenance.json', query_provenance)
    save('audit.json', value)
    pins = {**launch_before, **before,
            str(OVERLAY/'manifest.json'): storage.digest(OVERLAY/'manifest.json'),
            str(OVERLAY/'upload.json'): storage.digest(OVERLAY/'upload.json')}
    save('source_hashes.json', pins)
    print(json.dumps({k:value[k] for k in ('status','replay_items','passages_checked','unique_sources_checked',
         'replay_elapsed_seconds','query_stage_sums','replay_other_seconds','new_model_calls')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
