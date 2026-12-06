"""Offline audit of actual run evidence; no inference or production writes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .evidence import Evidence, ROOT, EXEC, TRACE, read

OUT = Path(__file__).resolve().parent


def main():
    evidence = Evidence()
    events = evidence.events()
    context = next(e['cm_context'] for e in reversed(events) if 'cm_context' in e)
    review, result = read(EXEC / 'terminal-review.json'), read(EXEC / 'result.json')['result']
    queries = review['query_review']['queries']
    gold = set(read(ROOT / 'data/task1_train_files_2026/clean_task1_train_labels_2026.json')['053591.txt'])
    decisions = [d for rows in review['decisions'].values() for d in rows.values()]
    actions = {e['action_id']: e for e in events if e['kind'] == 'action_started'}
    retrieval = []
    for e in events:
        if e['kind'] != 'action_result' or e['status'] != 'success':
            continue
        observation = (e.get('result') or {}).get('observation', {})
        dual = observation.get('dual_retrieval')
        if not dual:
            continue
        need = observation['m6_source_need']
        records = []
        for case in sorted(gold):
            scored = [r for r in dual['scored_passages'] if r['case_id'] == case]
            ranks = [i for i, r in enumerate(dual['scored_passages'], 1) if r['case_id'] == case]
            records.append({'case': case,
                'branches': {branch: {'rank': data.get('cases', []).index(case) + 1
                    if case in data.get('cases', []) else None, 'cases': len(data.get('cases', []))}
                    for branch, data in dual['branches'].items()},
                'union_rank': dual['case_union'].index(case) + 1 if case in dual['case_union'] else None,
                'pool_rank': dual['rerank_pool'].index(case) + 1 if case in dual['rerank_pool'] else None,
                'scored_passages': len(scored), 'best_rerank_rank': min(ranks) if ranks else None,
                'shortlist_passages': sum(h['case_id'] == case for h in observation['hits']),
                'origins': [origin for r in scored for origin in r['origins']]})
        retrieval.append({'query_id': e['action_id'], 'need_id': queries[e['action_id']]['need_id'],
            'anchor': need['a_anchor']['span_bytes'], 'supports': need.get('a_supports', []),
            'source_query': need['source_query_text'], 'model_query': need['retrieval_branches']['retrieval_query'],
            'branch_lengths': {k: len(v.get('cases', [])) for k, v in dual['branches'].items()},
            'case_union': len(dual['case_union']), 'pool_cases': len(dual['rerank_pool']),
            'passages_scored': len(dual['scored_passages']), 'missing_passage': dual['missing_passage'],
            'shortlist_passages': len(observation['hits']),
            'shortlist_cases': len({h['case_id'] for h in observation['hits']}), 'gold_stages': records})
    pred = set(review['prediction'])
    stage_counts = {}
    for stage in ('branches', 'union_rank', 'pool_rank', 'scored_passages', 'shortlist_passages'):
        cases = {r['case'] for q in retrieval for r in q['gold_stages']
                 if (any(v['rank'] for v in r['branches'].values()) if stage == 'branches' else r[stage])}
        stage_counts[stage] = sorted(cases)
    stage_counts['selected'] = sorted(pred & gold)
    gates = context['source_gate']
    source = (ROOT / 'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    gate_rows = []
    for key, g in gates.items():
        prop = g.get('proposition') or {}
        span = prop.get('span_bytes') or g.get('paragraph', {}).get('span_bytes')
        gate_rows.append({'id': key, 'decision': g.get('decision'), 'status': g.get('status'),
            'span': span, 'text': source[slice(*span)].decode('utf-8') if span else None,
            'reason': g.get('reason'), 'attribution': g.get('attribution'),
            'retrieval_query': g.get('retrieval_query'), 'supports': g.get('supports', g.get('a_supports'))})
    query_rows = []
    for key, q in queries.items():
        need = q['source_need']
        writer = need['query_source_context']
        scope = [need['a_anchor']['span_bytes'], *[r['span_bytes'] for r in need.get('a_supports', [])]]
        qdec = list(review['decisions'][key].values())
        writer_bytes = sum(r['span_bytes'][1] - r['span_bytes'][0] for r in writer['rows'])
        query_rows.append({'query_id': key, 'need_id': q['need_id'], 'anchor': need['a_anchor']['span_bytes'],
            'anchor_text': need['a_anchor']['text'], 'supports': need.get('a_supports', []),
            'model_query': need['retrieval_branches']['retrieval_query'],
            'writer_request_id': writer['writer_request_id'],
            'writer_context_spans': [r['span_bytes'] for r in writer['rows']],
            'writer_context_bytes': writer_bytes,
            'has_context_outside_anchor_supports': any(not any(a <= r['span_bytes'][0] < r['span_bytes'][1] <= b
                for a, b in scope) for r in writer['rows']),
            'relations': dict(Counter(d['citation_relation'] for d in qdec)),
            'selected': [d['candidate_id'] for d in qdec if d['decision'] == 'select']})
    # Derive costs/action counts directly from events, not just returned summary.
    receipts = [e for e in events if e['kind'] == 'request_result']
    errors = [e for e in events if e['kind'] == 'action_result' and e['status'] != 'success']
    err_rows = [{'action_id': e['action_id'], 'action': actions[e['action_id']]['action'],
                 'reason': e.get('reason'), 'status': e['status']} for e in errors]
    selected = []
    for d in decisions:
        if d['decision'] == 'select':
            selected.append({k: d.get(k) for k in ('candidate_id', 'query_id', 'need_id', 'request_id',
                'citation_relation', 'reason', 'scope', 'a_refs', 'b_refs', 'identity_refs')})
    summary = {'run_id': 'cpu-qwen38-053591-paired-20261205-01', 'sealed_generations': len(evidence.generations),
        'head_sha256': evidence.head_sha256, 'events': len(events), 'new_provider_calls': 0,
        'gold': sorted(gold), 'prediction': sorted(pred), 'true_positives': sorted(pred & gold),
        'false_positives_by_file_id': sorted(pred - gold), 'false_negatives': sorted(gold - pred),
        'precision': len(pred & gold) / len(pred), 'recall': len(pred & gold) / len(gold),
        'f1': 2 * len(pred & gold) / (len(pred) + len(gold)), 'gold_stages': stage_counts,
        'gate_decisions': dict(Counter(g['decision'] for g in gates.values())),
        'support_counts': dict(Counter(len(q['source_need'].get('a_supports', [])) for q in queries.values())),
        'relations': dict(Counter(d['citation_relation'] for d in decisions)),
        'receipt_statuses': dict(Counter(e['status'] for e in receipts)),
        'action_errors': len(errors), 'error_actions': dict(Counter(actions[e['action_id']]['action']['action'] for e in errors)),
        'controller_input_tokens_from_receipts': sum(e.get('input_tokens') or 0 for e in receipts),
        'controller_output_tokens_from_receipts': sum(e.get('output_tokens') or 0 for e in receipts),
        'source_context_outside_anchor': sum(q['has_context_outside_anchor_supports'] for q in query_rows),
        'unique_shortlist_cases': len({h['case_id'] for q in queries.values() for h in q['hits']}),
        'source_artifact_hashes': {str(p.relative_to(ROOT)).replace('\\', '/'): sha256(p.read_bytes()).hexdigest()
            for p in (EXEC / 'result.json', EXEC / 'terminal-review.json', TRACE)}}
    for name, value in [('SUMMARY.json', summary), ('RETRIEVAL_STAGES.json', retrieval),
                        ('SOURCE_NEEDS.json', query_rows), ('SOURCE_GATE.json', gate_rows),
                        ('SELECTED_DECISIONS.json', selected), ('ACTION_ERRORS.json', err_rows)]:
        path = OUT / name
        with path.open('x', encoding='utf-8') as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
