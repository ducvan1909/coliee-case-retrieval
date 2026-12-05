"""Audit recorded c3c2 output locally. No provider, replay action or namespace mutation."""
from collections import Counter
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_citation_p3 import core, continuation
from pipeline_v2.experiments.cm4_citation_p3.runner import _read_sealed

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/c3c2'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inventory(path):
    return {str(p.relative_to(path)): digest(p) for p in path.rglob('*') if p.is_file()}


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    before = inventory(RUN)
    manifest = core.load_manifest(RUN)
    folder = RUN / 'jobs' / manifest['jobs'][0]['job_id']
    native = folder / 'native'
    spec = read(folder / 'spec.json')
    continuation.verify_pins(spec['continuation']['parent_pins'])
    continuation.validate_child_inherited_artifacts(spec)
    outer = _read_sealed(folder / 'result.json')
    result = _read_sealed(folder / 'attempts/00001/native_result.json')
    events = Ledger(native / 'session').read()
    state = RunState(events)
    seed = read(folder / 'seed_events.json')
    assert len(seed) == 267 and events[1:267] == seed[1:]
    assert len(events) == 508 and events[-1]['kind'] == 'run_stopped'
    fresh = events[267:]
    counts = Counter(e['kind'] for e in fresh)
    assert counts == {'request_admitted': 60, 'request_result': 60,
                      'action_started': 60, 'action_result': 60, 'run_stopped': 1}
    assert not state.in_flight and not state.pending_action and not state.active_action
    assert state.final['stop_reason'] == 'budget'
    assert state.final['stop_detail'] == 'controller_request_cap'
    assert outer['status'] == result['status'] == 'partial' and result['error'] is None
    assert not result['safe_to_resume'] and not any(result['unknown_cost'].values())
    assert result['coverage']['native_final'] and not result['coverage']['whole_case_complete']
    assert state.usage()['requests'] == 129 and state.usage()['actions'] == 124
    assert state.final['prediction'] == result['prediction'] == ['004268.txt']

    admitted = {e['request_id']: e for e in fresh if e['kind'] == 'request_admitted'}
    receipts = [e for e in fresh if e['kind'] == 'request_result']
    policy = spec['expected_structured_outputs_policy']
    actions = Counter()
    request_audit = []
    for receipt in receipts:
        rid = receipt['request_id']
        request = admitted[rid]
        cm = read(native / 'session' / request['cm_manifest_path'])
        assert fingerprint(cm) == request['cm_manifest_sha256']
        assert sha256(request['payload'].encode()).hexdigest() == cm['payload_sha256']
        assert receipt['status'] == 'success' and receipt['error'] is None
        assert receipt['schema_validation'] == 'passed'
        meta = receipt['transport_metadata']
        assert meta['finish_reason'] == 'stop' and meta['compact_json_policy_verified'] is True
        assert meta['structured_outputs_policy'] == policy
        assert receipt['input_tokens'] == request['admitted_input_tokens'] == meta['input_tokens']
        rawdir = native / 'raw_requests' / rid
        raw = _read_sealed(rawdir / 'provider_result.json')
        attempt = _read_sealed(rawdir / 'attempt.json')
        submission = _read_sealed(rawdir / 'submission.json')
        capture = _read_sealed(rawdir / 'capture.json')
        text_bytes = (rawdir / 'text.txt').read_bytes()
        assert raw['text'].encode() == text_bytes
        assert capture['text_sha256'] == sha256(text_bytes).hexdigest()
        assert capture['provider_result_sha256'] == digest(rawdir / 'provider_result.json')
        assert raw['finish_reason'] == 'stop' and raw['structured_outputs_policy'] == policy
        assert raw['input_tokens'] == receipt['input_tokens']
        assert raw['output_tokens'] == receipt['output_tokens']
        assert submission['call_id'] == meta['call_id']
        Draft202012Validator(cm['schema']).validate(json.loads(raw['text']))
        Draft202012Validator(cm['schema']).validate(json.loads(receipt['raw_model_reply']))
        assert receipt['raw_model_reply'] == raw['text']
        starts = [e for e in fresh if e['kind'] == 'action_started' and e['request_id'] == rid]
        assert len(starts) == 1 and starts[0]['action'] == receipt['action']
        completed = [e for e in fresh if e['kind'] == 'action_result' and e['action_id'] == starts[0]['action_id']]
        assert len(completed) == 1 and completed[0]['status'] == 'success'
        actions[receipt['action']['action']] += 1
        request_audit.append({'request_id': rid, 'call_id': meta['call_id'],
                              'admission_seq': request['seq'], 'receipt_seq': receipt['seq'],
                              'action_id': starts[0]['action_id'], 'action_seq': completed[0]['seq'],
                              'action': receipt['action']['action'], 'input_tokens': receipt['input_tokens'],
                              'output_tokens': receipt['output_tokens'],
                              'provider_latency_ms': receipt['provider_latency_ms'],
                              'manifest_sha256': request['cm_manifest_sha256'],
                              'payload_sha256': cm['payload_sha256'], 'raw_capture': meta['raw_capture']})
    assert actions == {'conclude_candidate': 26, 'conclude_search_query': 3, 'search_corpus': 3,
                       'open_candidate_passages': 25, 'show_context_page': 3}
    assert (min(r['output_tokens'] for r in receipts), max(r['output_tokens'] for r in receipts)) == (30, 216)
    rawdirs = [p for p in (native / 'raw_requests').iterdir() if p.is_dir()]
    assert len(rawdirs) == 61
    for p in rawdirs:
        for name in ('attempt.json', 'submission.json', 'provider_result.json', 'capture.json'):
            _read_sealed(p / name)
        assert digest(p / 'text.txt') == read(p / 'capture.json')['text_sha256']

    ctx = next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    decisions = [d for group in ctx['candidate_conclusions'].values() for d in group.values()]
    labels = Counter(d['citation_relation'] for d in decisions)
    assert len(decisions) == 31 and labels == {'cites_B': 1, 'cites_other': 4, 'unresolved': 26}
    # Preserve exactly what the model decided, including uncertainty. These are not gold labels.
    provenance = []
    completed_action_ids = {e['action_id'] for e in events if e['kind'] == 'action_result' and e['status'] == 'success'}
    for d in decisions:
        assert d['status'] == 'final' and d['contract_version'] == 'citation_v1'
        assert d['request_id'] in state.requests and d['action_id'] in completed_action_ids
        refs = set(d['a_refs'] + d['b_refs'] + d['identity_refs'])
        records = {ref: state.catalog[ref] for ref in sorted(refs)}
        for ref, record in records.items():
            source = ROOT / 'data/task1_train_files_2026/cases' / record['case_id']
            data = source.read_bytes()
            assert sha256(data).hexdigest() == record['source_hash']
            begin, end = record['span_bytes']
            assert data[begin:end].decode('utf-8') == record['text']
            assert sha256(data[begin:end]).hexdigest() == record['text_sha256']
        source = ROOT / 'data/task1_train_files_2026/cases' / d['candidate_id']
        assert digest(source) == d['source_binding']['candidate_source_hash']
        provenance.append({'decision': d, 'records': records, 'semantic_gold_status': 'not_assessed'})
    assert len(state.final['approved_source_need_ids']) == 25
    assert not state.final['unresolved_source_need_ids']
    assert state.final['unresolved_search_query_count'] == 4
    assert len(ctx['query_conclusions']) == 3
    assert all(q['outcome'] == 'partially_resolved' for q in ctx['query_conclusions'].values())
    cov = result['coverage']
    assert cov['native']['queries'] == 4 and cov['native']['query_candidate_pairs'] == 39
    assert cov['source_survey']['coverage']['assessed_bytes'] == 21403
    assert cov['source_survey']['coverage']['unassessed_bytes'] == 0
    # Four queries remain unresolved: three have partial closures, one is still open.
    remaining = {'approved_unsearched_need_ids': state.final['approved_source_need_ids'],
                 'source_need_records': ctx['source_gate'], 'search_records': ctx['source_gate_searches'],
                 'query_conclusions': ctx['query_conclusions'],
                 'unresolved_query_ids': state.final['unresolved_search_query_ids'],
                 'query_candidate_pairs_without_conclusion': 39 - len(decisions),
                 'unresolved_decisions': [d for d in decisions if d['citation_relation'] == 'unresolved'],
                 'warning': 'Model reasons are recorded claims, not independently verified legal findings.'}

    components = result['components']
    controller, embed, rank = (components[k] for k in ('controller', 'embedding', 'reranker'))
    assert sum(r['input_tokens'] for r in receipts) == controller['reported_input_tokens'] == 263068
    assert sum(r['output_tokens'] for r in receipts) == controller['reported_output_tokens'] == 5345
    assert isclose(sum(r['provider_latency_ms'] for r in receipts), controller['reported_provider_latency_ms'])
    assert controller['requests'] == controller['actions'] == 60 and controller['retries'] == 0
    assert not any(v for k, v in controller.items() if k.startswith('unknown_'))
    assert embed['model_requests'] == len(embed['provider_attempts']) == 3
    assert sum(a['receipt']['input_tokens'] for a in embed['provider_attempts']) == embed['known_input_tokens'] == 242
    assert all(a['status'] == 'success' and not a['error'] for a in embed['provider_attempts'])
    assert not any(v for k, v in embed.items() if k.startswith('unknown_'))
    assert rank['admitted'] == rank['completed'] == 3 and rank['failed'] == 0
    assert rank['known_input_tokens'] == 49909
    assert rank['unknown_reservations'] == rank['unaccounted_admissions'] == 0
    for r in embed['search_receipts']:
        assert r['status'] == 'success' and digest(native / r['diagnostic_path']) == r['diagnostic_sha256']
    fresh_cost = {'input_tokens': 263068 + 242 + 49909, 'output_tokens': 5345,
                  'latency_ms': controller['reported_provider_latency_ms'] +
                                1000 * (embed['reported_client_rpc_seconds'] + rank['observed_elapsed_seconds'])}
    for k, value in fresh_cost.items():
        assert isclose(value, result['cost'][k])
        assert isclose(value, outer['cost'][k])
        assert isclose(value, result['cumulative_native_cost'][k] - result['inherited_cost'][k])

    old = read(ROOT / 'pipeline_v2/reviews/cm4_citation_compact_actual_20261128/audit.json')['aggregate']
    aggregate = {'known_controller_requests_with_usage': old['known_controller_requests_with_usage'] + 60,
                 'unknown_controller_submissions': old['unknown_controller_submissions'],
                 'charged_controller_slots': old['charged_controller_slots'] + 60,
                 'known_embedding_requests': old['known_embedding_requests'] + 3,
                 'known_reranker_requests': old['known_reranker_requests'] + 3,
                 'known_cost_floor': {k: old['known_cost_floor'][k] + fresh_cost['latency_ms' if k == 'component_latency_ms' else k]
                                      for k in old['known_cost_floor']},
                 'unknown_cost': old['unknown_cost'], 'unknown_call_reserved_input': 6717,
                 'unknown_call_reserved_output': 1024, 'remaining_controller_requests': 0,
                 'remaining_embedding_requests': 11, 'remaining_reranker_requests': 4}
    assert aggregate['charged_controller_slots'] == 200
    assert aggregate['known_controller_requests_with_usage'] == 199 and aggregate['unknown_controller_submissions'] == 1
    assert aggregate['known_cost_floor']['input_tokens'] == 1092647
    assert aggregate['known_cost_floor']['output_tokens'] == 34120
    histories = [('cache/p3c3', 'cm4_citation_p3_actual_20261128'),
                 ('cache/t68p1', 'cm4_citation_t68_probe_actual_20261128'),
                 ('cache/c3c1', 'cm4_citation_continuation_actual_20261128'),
                 ('cache/cjson2', 'cm4_citation_compact_actual_20261128')]
    for directory, review in histories:
        assert inventory(ROOT / directory) == read(ROOT / 'pipeline_v2/reviews' / review / 'run_hashes.json')
    for directory, review, filename in [
        ('cache/cm4-citation-p3-live-citation-065831-20261127', 'cm4_citation_p3_live_failurefix_20261127', 'failed_run_hashes.json'),
        ('cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127', 'cm4_citation_p3_pathfix_20261128', 'run_hashes.json')]:
        assert inventory(ROOT / directory) == read(ROOT / 'pipeline_v2/reviews' / review / filename)
    for key in ('parent_inventory', 'recovery_inventory'):
        for path, h in read(ROOT / 'cache/cjson2/plan.json')['replacement_authorization'][key].items():
            assert digest(Path(path)) == h
    assert before == inventory(RUN)
    audit = {'status': 'PASS_OBSERVED_RUNTIME_PARTIAL_BUDGET_STOP', 'new_codex_provider_calls': 0,
             'event_count': 508, 'fresh_event_counts': dict(counts), 'fresh_actions': dict(actions),
             'fresh_requests': request_audit, 'raw_seals_checked': 244, 'policy': policy,
             'output_token_range': [30, 216], 'fresh_cost': fresh_cost, 'components': components,
             'inherited_cost': result['inherited_cost'], 'inherited_components': result['inherited_components'],
             'cumulative_native_cost': result['cumulative_native_cost'],
             'cumulative_native_components': result['cumulative_native_components'], 'aggregate': aggregate,
             'coverage': cov, 'final': state.final, 'citation_labels': dict(labels),
             'partial_query_closures': 3, 'queries_without_closure': 1,
             'pairs_without_conclusion': 8, 'source_hash': digest(ROOT / 'data/task1_train_files_2026/cases/065831.txt'),
             'namespace_unchanged': True, 'history_hashes_unchanged': True, 'strict_code_binding': True,
             'limits': 'Runtime/protocol observed branch passed; whole case remains incomplete. No semantic/gold/F1 acceptance. Controller budget exhausted; no further run authorized. cjson1 usage remains unknown.'}
    save('citation_provenance.json', provenance)
    save('remaining_work.json', remaining)
    save('audit.json', audit)
    save('run_hashes.json', before)
    print(json.dumps({k: audit[k] for k in ('status', 'new_codex_provider_calls', 'citation_labels', 'pairs_without_conclusion')}))


if __name__ == '__main__':
    main()
