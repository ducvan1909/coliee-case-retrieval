"""Read sealed P2 artifacts and write a separate audit; never run a controller."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_citation_p2 import live


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-citation-p2-phase-context-20261127'


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def files_at(directory):
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes())
            for p in sorted(directory.rglob('*')) if p.is_file()}


def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    before = files_at(RUN)
    plan, snapshot = live.load_prepared(RUN)
    result = read(RUN / 'result.json')
    assert read(RUN / 'result.sha256.json') == {'sha256': digest((RUN / 'result.json').read_bytes())}
    events = Ledger(RUN / 'session').read()
    assert result['ledger_binding'] == {'events': len(events), 'events_sha256': fingerprint(events)}
    assert result['snapshot_sha256'] == plan['snapshot_sha256']
    assert result['scope']['experiment_scope_complete'] and result['scope']['experiment_review_complete']
    assert result['scope']['safe_boundary'] and not result['native_case_complete']
    assert result['native_final'] is None and not result['resumable_checkpoint']
    assert result['new_search_embedding_rerank_calls'] == 0
    historical = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p2_followup_20261127/historical_namespace_hashes.json')
    for directory, expected in historical.items():
        directory = Path(directory)
        actual = {str(p.relative_to(directory)): digest(p.read_bytes())
                  for p in directory.rglob('*') if p.is_file()}
        assert actual == expected, f'Historical namespace changed: {directory}'

    admitted = {e['request_id']: e for e in events if e['kind'] == 'request_admitted'}
    receipts = {e['request_id']: e for e in events if e['kind'] == 'request_result'}
    assert len(admitted) == len(receipts) == 22 and admitted.keys() == receipts.keys()
    rows, manifests = [], {}
    for request_id, a in admitted.items():
        receipt = receipts[request_id]
        path = RUN / 'session' / a['cm_manifest_path']
        assert digest(path.read_bytes()) == a['cm_manifest_sha256']
        manifest = read(path)
        manifests[request_id] = manifest
        spec, meta = a['cm_prompt_spec'], receipt['transport_metadata']
        assert digest(a['payload'].encode()) == manifest['payload_sha256'] == spec['payload_sha256']
        assert fingerprint(manifest['schema']) == manifest['schema_sha256'] == spec['schema_sha256']
        raw_action = json.loads(receipt['raw_model_reply'])
        Draft202012Validator.check_schema(manifest['schema'])
        Draft202012Validator(manifest['schema']).validate(raw_action)
        assert receipt['received_response'] and receipt['status'] == 'success'
        assert receipt['schema_validation'] == 'passed' and meta['finish_reason'] == 'stop'
        assert not a['retry_of'] and not a['cm_scripted_offline']
        assert receipt['input_tokens'] == a['admitted_input_tokens'] == spec['input_tokens'] == meta['input_tokens']
        assert meta['rendered_prompt_sha256'] == spec['rendered_prompt_sha256']
        assert meta['instruction_sha256'] == spec['instructions_sha256']
        assert meta['model'] == plan['controller']['model']
        assert meta['revision'] == plan['controller']['revision']
        assert meta['vllm_version'] == plan['controller']['vllm_version']
        rows.append({'request_id': request_id, 'seq': a['seq'], 'query_id': a['cm_search_query_id'],
                     'profile': spec['profile_id'], 'action': receipt['action']['action'],
                     'manifest': path.relative_to(ROOT).as_posix(), 'manifest_sha256': digest(path.read_bytes()),
                     'payload_sha256': spec['payload_sha256'], 'schema_sha256': spec['schema_sha256'],
                     'rendered_prompt_sha256': spec['rendered_prompt_sha256'],
                     'raw_response_sha256': digest(receipt['raw_model_reply'].encode()),
                     'input_tokens': receipt['input_tokens'], 'output_tokens': receipt['output_tokens'],
                     'provider_latency_ms': receipt['provider_latency_ms'],
                     'transport_elapsed_ms': receipt['transport_elapsed_ms'],
                     'call_id': meta['call_id'], 'finish_reason': meta['finish_reason'], 'gpu': meta['gpu'],
                     'nested_anyOf': any('anyOf' in (b.get('properties', {}).get('args') or {})
                                         for b in manifest['schema'].get('anyOf', [])),
                     'schema_valid': True, 'input_parity': True})

    p1 = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p1_results_20261126/source_packets.json')
    cases = {}
    for edge in result['edges']:
        pair = next(p for p in snapshot['experiment_scope']['pairs'] if p['case_id'] == edge['candidate_id'])
        case_id = f"Q{pair['ordinal']:02}_{edge['candidate_id'].removesuffix('.txt')}"
        a = admitted[edge['request_id']]
        refs = {e['ref']: e for e in a['excerpts']}
        for role, used in edge['refs'].items():
            assert all(ref in refs for ref in used), (case_id, role)
        for excerpt in refs.values():
            raw = (ROOT / 'data/task1_train_files_2026/cases' / excerpt['case_id']).read_bytes()
            lo, hi = excerpt['span_bytes']
            text_bytes = excerpt['text'].encode('utf-8')
            assert digest(raw) == excerpt['source_hash']
            assert raw[lo:hi] == text_bytes
            assert digest(text_bytes) == excerpt['text_sha256']
        def spans(excerpts):
            return sorted({(e['case_id'], *e['span_bytes']) for e in excerpts})
        p2_spans, p1_spans = spans(refs.values()), spans(p1[case_id]['excerpts'])
        cases[case_id] = {'pair': pair, 'edge': edge, 'receipt': receipts[edge['request_id']],
                          'decision_manifest': (RUN / 'session' / a['cm_manifest_path']).relative_to(ROOT).as_posix(),
                          'decision_payload_sha256': digest(a['payload'].encode()),
                          'excerpts': list(refs.values()), 'source_bytes_verified': True,
                          'p1_comparison': {'p1_label': p1[case_id]['p1_label'],
                                            'p1_payload_sha256': p1[case_id]['payload_sha256'],
                                            'same_excerpt_span_set': p2_spans == p1_spans,
                                            'p2_spans': p2_spans, 'p1_spans': p1_spans,
                                            'causal_comparison': False, 'binary_expected': None}}

    closes = []
    for request_id, receipt in receipts.items():
        if receipt['action']['action'] != 'conclude_search_query':
            continue
        a, manifest = admitted[request_id], manifests[request_id]
        payload = json.loads(a['payload'])
        cards = payload['m6']['cm_page']['candidates']
        assert all(c['review_complete'] and c['conclusion_status'] == 'final' for c in cards)
        instructions = a['cm_prompt_spec']['instructions']
        closes.append({'request_id': request_id, 'query_id': a['cm_search_query_id'],
                       'excerpts_count': len(payload['excerpts']),
                       'current_payload_source_refs_count': len(payload['current_payload_source_refs']),
                       'candidate_cards': cards, 'previous_judgment_present': True,
                       'missing_summary_fields': ['citation_relation', 'reason', 'refs', 'packet_id', 'hypothesis_id'],
                       'only_offered_action': [b['properties']['action']['const'] for b in manifest['schema']['anyOf']],
                       'reason': receipt['action']['args']['reason'],
                       'instructions': instructions,
                       'last_action_feedback': payload.get('last_action_feedback')})

    usage = result['usage']
    assert sum(r['input_tokens'] for r in rows) == usage['reported_input_tokens'] == 65846
    assert sum(r['output_tokens'] for r in rows) == usage['reported_output_tokens'] == 2091
    assert abs(sum(r['provider_latency_ms'] for r in rows) - usage['reported_provider_latency_ms']) < .001
    assert abs(sum(r['transport_elapsed_ms'] for r in rows) - usage['observed_transport_elapsed_ms']) < .001
    after = files_at(RUN)
    assert before == after, 'Audit changed the original namespace'
    write('source_packets.json', cases)
    write('query_closures.json', closes)
    write('namespace_hashes.json', before)
    write('validation.json', {'run': RUN.relative_to(ROOT).as_posix(), 'status': 'PASS',
          'audit_type': 'read-only artifact/provenance/schema; no controller/tokenizer run',
          'events': len(events), 'event_kinds': dict(Counter(e['kind'] for e in events)),
          'scope': result['scope'], 'usage': usage, 'requests': rows,
          'action_counts': dict(Counter(r['action'] for r in rows)),
          'profile_counts': dict(Counter(r['profile'] for r in rows)),
          'decision_source_rows_verified': sum(len(c['excerpts']) for c in cases.values()),
          'decision_reason_at_240_chars': [k for k, c in cases.items() if len(c['edge']['reason']) == 240],
          'first_receipt_startup_seconds': receipts[next(iter(admitted))]['transport_metadata']['startup_seconds'],
          'namespace_unchanged': True, 'code_binding_matches': True, 'new_provider_calls': 0,
          'historical_namespaces_byte_unchanged': len(historical),
          'semantic_acceptance': 'not_established', 'full_290_authorized': False})
    print(json.dumps({'status': 'PASS', 'requests': len(rows), 'source_rows': sum(len(c['excerpts']) for c in cases.values()),
                      'usage': usage, 'profiles': dict(Counter(r['profile'] for r in rows)),
                      'namespace_unchanged': before == after}, ensure_ascii=False))


if __name__ == '__main__':
    main()
