"""Offline semantic-review evidence; does not alter decisions or runtime payloads."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
EVALUATION = ROOT / 'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def analyze():
    terminal = EVALUATION / 'terminal-review.json'
    original_paths = [*EVALUATION.glob('*.json'), ROOT / 'cache/f053591/result.json']
    before = {str(path.relative_to(ROOT)): digest(path) for path in original_paths}
    review = json.loads(terminal.read_text(encoding='utf-8'))
    records = review['source_records']
    sources = {}

    def source(case):
        if case not in sources:
            sources[case] = (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()
        return sources[case]

    def excerpt(case, start, end):
        raw = source(case)
        assert 0 <= start < end <= len(raw)
        selected = raw[start:end]
        return {'case_id': case, 'source_hash': sha256(raw).hexdigest(),
                'span_bytes': [start, end], 'text': selected.decode('utf-8'),
                'text_sha256': sha256(selected).hexdigest()}

    for record in records.values():
        rebuilt = excerpt(record['case_id'], *record['span_bytes'])
        assert all(rebuilt[key] == record[key] for key in rebuilt)

    queries = review['query_review']['queries']
    decisions = [d for group in review['decisions'].values() for d in group.values()]
    for qid, query in queries.items():
        assert query['candidate_conclusions'] == review['decisions'][qid]
    counts = Counter(d['citation_relation'] for d in decisions)
    assert counts == {'cites_B': 3, 'cites_other': 72, 'unresolved': 70}
    focus_ids = {'030760.txt', '038147.txt', '034951.txt', '094029.txt',
                 '076206.txt', '044868.txt', '026060.txt', '065650.txt', '012647.txt'}
    focus = [d for d in decisions if d['candidate_id'] in focus_ids]
    refs = {ref for d in focus for role in ('a_refs', 'b_refs', 'identity_refs') for ref in d[role]}
    inventory = []
    for qid, query in sorted(queries.items(), key=lambda item: item[1]['source_need']['a_sources'][0]['span_bytes']):
        need = query['source_need']
        inventory.append({'query_id': qid, 'need_id': query['need_id'],
                          'a_sources': need['a_sources'], 'a_paragraph': need['a_paragraph'],
                          'retrieval_query_text': need['source_query_text'],
                          'candidates': list(query['candidate_conclusions']),
                          'relation_counts': dict(Counter(d['citation_relation'] for d in query['candidate_conclusions'].values())),
                          'query_conclusion': query['conclusion']})
    all_candidates = {d['candidate_id'] for d in decisions}
    assert not {'009880.txt', '036378.txt'} & all_candidates
    missing_need = next(q for q in queries.values() if q['need_id'] == 'need-b8a582bdea5dd155e764651b')
    assert missing_need['source_need']['source_query_text'] == source('053591.txt')[8168:8589].decode('utf-8')
    gold = json.loads((EVALUATION / 'metrics.json').read_text(encoding='utf-8'))
    output = {
        'status': 'PASS_OFFLINE_EVIDENCE_VERIFIED_NOT_ALL_DECISIONS_ADJUDICATED',
        'query_case_id': '053591.txt', 'offline_gold_only': True,
        'new_provider_calls': 0, 'runtime_decisions_modified': False,
        'original_artifact_hashes': before, 'source_refs_reverified': len(records),
        'relation_counts': dict(counts), 'unique_candidates': len(all_candidates),
        'reason_at_schema_max_240': sum(len(d['reason']) == 240 for d in decisions),
        'queries': inventory, 'focus_decisions': focus,
        'focus_source_records': {ref: records[ref] for ref in sorted(refs)},
        'missing_shortlist_gold_source_excerpts': [
            excerpt('009880.txt', 0, 653), excerpt('009880.txt', 653, 1684),
            excerpt('009880.txt', 1955, 2502), excerpt('036378.txt', 0, 720),
            excerpt('036378.txt', 2756, 3182), excerpt('036378.txt', 3505, 3896),
            excerpt('036378.txt', 5137, 5535)],
        'metrics_unchanged': gold,
        'limits': ['No frozen per-decision payload/raw wire audit',
                   'No full retrieval union/reranker ablation',
                   'Gold identity is not reconstructed from redacted headers alone',
                   'All reasons inspected; semantic source adjudication limited to examples']}
    assert before == {str(path.relative_to(ROOT)): digest(path) for path in original_paths}
    destination = OUT / 'evidence.json'
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(output, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'status': output['status'], 'verified_refs': len(records),
                      'focus_decisions': len(focus), 'source_hashes_unchanged': True}))


if __name__ == '__main__':
    analyze()
