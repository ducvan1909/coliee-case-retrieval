"""Bounded offline reproductions of source segmentation and host validation."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.experiments.context_manager_v2 import citation_contract, source_gate

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def audit():
    paths = [ROOT / 'cache/f053591/result.json',
             * (ROOT / 'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation').glob('*.json')]
    before = {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}
    manifest = json.loads((ROOT / 'cache/f053591b/manifest.json').read_text(encoding='utf-8'))
    names = [f'pipeline_v2/experiments/context_manager_v2/{name}.py' for name in (
        'citation_contract', 'passage_review', 'evidence_packet', 'engine', 'prompt_profiles',
        'survey_policy', 'source_gate', 'citation_lookup', 'dual_search')]
    names += ['pipeline_v2/experiments/cm4_citation_probe/prompts.py',
              'pipeline_v2/experiments/cm4_modal_runtime/worker.py']
    pins = {}
    for name in names:
        actual = sha256((ROOT / name).read_bytes()).hexdigest()
        assert actual == manifest['code'][name], name
        pins[name] = actual
    review = json.loads((ROOT / 'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/terminal-review.json').read_text(encoding='utf-8'))
    raw = (ROOT / 'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    digest = sha256(raw).hexdigest()
    windows = []
    for left, right, handle, full_end in [(8591, 9615, 'p000024', 9918), (10475, 11499, 'p000028', 12177)]:
        ref = f'offline-window-{left}-{right}'
        record = {'ref': ref, 'case_id': '053591.txt', 'source_hash': digest,
                  'span_bytes': [left, right], 'text': raw[left:right].decode('utf-8')}
        payload = {'query_id': '053591.txt', 'query_source_hash': digest,
                   'current_payload_source_refs': [ref], 'excerpts': [record],
                   'm6': {'a_paragraphs': {'p': {'source_ref': ref, 'span_bytes': [left, right],
                       'paragraph_handle': handle, 'paragraph_span_bytes': [left, full_end],
                       'paragraph_coverage': 'partial'}}}}
        segments = source_gate.segments(payload)
        payload['m6']['source_gate_segments'] = segments
        windows.append({'window': [left, right], 'bytes': right-left,
                        'segments': [{'span_bytes': s['span_bytes'],
                                      'text': raw[s['span_bytes'][0]:s['span_bytes'][1]].decode('utf-8')}
                                     for s in segments.values()]})
        if left == 8591:
            assert [s['span_bytes'] for s in segments.values()] == [[8591,8868],[8868,9212],[9212,9615]]
            args = {'paragraph_ref': 'p', 'decision': 'search_needed', 'attribution': 'quoted_source',
                    'reason_code': 'quoted_authority', 'reason': 'Offline reproduction of selectable tail.',
                    'context_complete': False, 'sufficient_for_search': True,
                    'missing_context': '', 'proposition_ref': 'p.s3'}
            admitted = source_gate.evaluate_bound(payload, args, [{'handle': handle}])
            assert admitted['status'] == 'approved' and admitted['context_complete'] is False
            assert admitted['proposition']['text'].endswith('risk s')
        else:
            assert [s['span_bytes'] for s in segments.values()][:2] == [[10475,10635],[10635,10892]]
    chosen = next(d for group in review['decisions'].values() for d in group.values()
                  if d['candidate_id'] == '094029.txt' and d['citation_relation'] == 'cites_B')
    # This is a constructed protocol-only packet, not a recovered frozen request.
    packet = {'contract_version': 'citation_v1', 'query_id': chosen['query_id'],
              'case_id': chosen['candidate_id'], 'packet_id': 'offline-constructed-not-executed',
              'a_refs': chosen['a_refs'], 'b_identity_refs': chosen['identity_refs'],
              'b_rule_refs': chosen['b_refs'], 'source_hypothesis': {
                  k: deepcopy(chosen[k]) for k in ('hypothesis_id','scope','target_status')}}
    query = review['query_review']['queries'][chosen['query_id']]
    accepted = []
    for label in ('cites_B', 'cites_other'):
        args = {k: deepcopy(chosen[k]) for k in citation_contract.final_fields([], [], [])}
        args['citation_relation'] = label
        result = citation_contract.validate(args, packet, query, '094029.txt',
            review['source_records'], set(review['source_records']), '053591.txt')
        accepted.append(result['citation_relation'])
    assert before == {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}
    result = {'status': 'PASS_OFFLINE_MECHANISM_REPRODUCTIONS_NOT_MODEL_ABLATION',
              'new_provider_calls': 0, 'production_modified': False,
              'original_artifact_hashes': before, 'verified_run_code_pins': pins,
              'source_hash': digest, 'segmentation': windows,
              'constructed_tail_assessment': {'status': admitted['status'],
                  'context_complete': admitted['context_complete'],
                  'sufficient_for_search': admitted['sufficient_for_search'],
                  'span_bytes': admitted['proposition']['span_bytes']},
              'constructed_packet_host_accepted_labels': accepted,
              'saved_shortlist_hits': sum(len(q['hits']) for q in review['query_review']['queries'].values()),
              'saved_pairs': sum(len(q['candidate_ids']) for q in review['query_review']['queries'].values()),
              'limits': ['Constructed packet/assessment only; no historical actions rewritten',
                         'No full retrieval union to locate missing-gold rank loss',
                         'No ablation proving effect size of fragmentation or 240-char cap',
                         'No complete per-decision frozen payload/raw wire replay']}
    with (OUT / 'causal-evidence.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'status': result['status'], 'pins': len(pins),
                      'tail_status': admitted['status'], 'host_labels': accepted,
                      'shortlist_hits': result['saved_shortlist_hits'], 'pairs': result['saved_pairs']}))


if __name__ == '__main__':
    audit()
