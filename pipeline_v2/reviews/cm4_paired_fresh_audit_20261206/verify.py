"""Verify audit arithmetic, literal sources and bound run artifacts offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from .evidence import Evidence, ROOT, RUN, EXEC, TRACE, read

OUT = Path(__file__).resolve().parent


def main():
    e = Evidence()
    result = read(EXEC / 'result.json')
    raw, submission = read(EXEC / 'returned-raw.json'), read(EXEC / 'submission.json')
    terminal = read(EXEC / 'terminal-review.json')
    h = lambda path: sha256(path.read_bytes()).hexdigest()
    assert submission['admission_sha256'] == h(EXEC / 'admission.json')
    assert submission['bound_plan_sha256'] == result['bound_plan_sha256'] == h(RUN / 'BOUND_PLAN.json')
    assert result['submission_sha256'] == h(EXEC / 'submission.json')
    assert raw['raw'] == result['result'] and raw['receipt'] == result['receipt']
    assert result['receipt']['call_id'] == submission['call_id']
    assert h(EXEC / 'terminal-review.json') == result['result']['terminal_review']['sha256']
    assert (EXEC / 'terminal-review.json').stat().st_size == result['result']['terminal_review']['bytes']
    assert terminal['prediction'] == result['result']['prediction']
    sources = {}
    for row in terminal['source_records'].values():
        case = row['case_id']
        if case not in sources:
            sources[case] = (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()
        source = sources[case]
        cut = source[slice(*row['span_bytes'])]
        assert sha256(source).hexdigest() == row['source_hash']
        assert sha256(cut).hexdigest() == row['text_sha256'] and cut.decode('utf-8') == row['text']
    trace = read(TRACE)
    assert len(e.generations) == len(trace['sealed_generations']) == 2985
    assert len(trace['action_evidence_trace']) == 3589
    rows = trace['action_evidence_trace']
    kinds = Counter(r['kind'] for r in rows)
    assert all(kinds[k] == 897 for k in ('request_admitted', 'request_result', 'action_started', 'action_result'))
    summary = read(OUT / 'SUMMARY.json')
    assert summary['events'] == 3589 and summary['sealed_generations'] == 2985
    stages = read(OUT / 'RETRIEVAL_STAGES.json')
    assert len(stages) == 22 and sum(q['passages_scored'] for q in stages) == 1643
    assert sum(q['shortlist_passages'] for q in stages) == 220
    assert len(summary['gold_stages']['pool_rank']) == 4 and len(summary['gold_stages']['selected']) == 2
    decisions = [d for group in terminal['decisions'].values() for d in group.values()]
    assert len(decisions) == 211
    assert dict(Counter(d['citation_relation'] for d in decisions)) == summary['relations']
    assert sum(len(d['reason']) == 240 for d in decisions) == 87
    assert sum(len(d['reason']) == 240 and d['decision'] == 'select' for d in decisions) == 10
    final = result['result']
    assert final['cost']['input_tokens'] == (summary['controller_input_tokens_from_receipts']
        + final['cache']['known_input_tokens'])
    assert final['cost']['output_tokens'] == summary['controller_output_tokens_from_receipts']
    manifest = read(ROOT / read(RUN / 'PREPARATION.json')['manifest']['path'])
    relevant = ['passage_review', 'citation_contract', 'source_gate', 'shared_query_source_context',
                'dual_search', 'evidence_packet', 'prompt_profiles', 'model_view']
    code_checks = {}
    for name in relevant:
        path = 'pipeline_v2/experiments/context_manager_v2/' + name + '.py'
        code_checks[path] = {'frozen_sha256': manifest['code'][path],
                            'current_sha256': h(ROOT / path),
                            'matches': h(ROOT / path) == manifest['code'][path]}
    missing = []
    for name, record in e.files.items():
        if '/waves/' in name and (name.endswith('/lexical.json') or name.endswith('/result.json')):
            if not (EXEC / 'monitor/checkpoint-cache/blobs' / record['sha256']).exists():
                missing.append({'path': name, **record})
    for name in ('REPORT.md', 'DECISION_REVIEW.md', 'OPERATIONS_REVIEW.md'):
        for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', (OUT / name).read_text(encoding='utf-8')):
            if link != 'VERIFICATION.json':
                assert (OUT / link).resolve().exists(), 'Missing link: ' + link
    proof = {'status': 'PASS_OFFLINE_AUDIT_EVIDENCE',
        'scope': 'audit artifacts, chain, final bindings, arithmetic and literal sources; not full semantic accuracy',
        'new_provider_calls': 0, 'network_calls': 0, 'production_edits': False,
        'sealed_generations': 2985, 'events': 3589, 'literal_source_records_verified': len(terminal['source_records']),
        'bindings_verified': True, 'independent_reviewers': ['audit_fresh_decisions', 'audit_fresh_operations'],
        'current_vs_frozen_code': code_checks,
        'prompt_note': 'Frozen manifest instructions were inspected; current prompt file drift does not change historical model inputs',
        'unavailable_local_wave_blobs': missing,
        'artifact_pins': {p.name: h(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name != 'VERIFICATION.json'},
        'input_pins': {str(p.relative_to(ROOT)).replace('\\', '/'): h(p)
                       for p in (EXEC / 'result.json', EXEC / 'terminal-review.json', TRACE)},
        'limitations': ['No new inference or semantic ablation', 'No gold changes or file merges',
                       'Some raw lexical/dense wave blobs only have descriptors locally',
                       'No live Modal or billing verification']}
    with (OUT / 'VERIFICATION.json').open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({k: proof[k] for k in ('status', 'sealed_generations', 'events',
                                          'literal_source_records_verified', 'new_provider_calls')}))


if __name__ == '__main__':
    main()
