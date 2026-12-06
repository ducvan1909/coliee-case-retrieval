"""Verify collected diagnostic/retirement artifacts locally, without provider calls."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic import core
from pipeline_v2.experiments.cm4_need_diagnostic.retrieval import query_inventory

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
JOURNAL = ROOT / 'cache/cm4-need-diagnostic/needdiag-qwen38-053591-20261205-01'


def main():
    guard = ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_guard_20261205/READY.json'
    retirement = ROOT / 'pipeline_v2/reviews/cm4_fullcase_retirement_20261205/READY.json'
    for ready_path in (guard, retirement):
        for name, pin in read_json(ready_path)['artifact_pins'].items():
            assert digest(ROOT / name) == pin, name
    plan = read_json(ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_20261205/PLAN.json')
    paths = list(JOURNAL.glob('AG-report-guard-*.json'))
    assert len(paths) == 1
    saved = read_json(paths[0])
    regenerated = core.report(plan, JOURNAL)
    assert regenerated == saved['controller']
    inventory = read_json(JOURNAL / 'retrieval-inventory.json')
    assert query_inventory(plan, regenerated) == inventory['inventory']
    from pipeline_v2.passages import PinnedTokenizer
    from pipeline_v2.retrieval.runtime import validate_response
    from pipeline_v2.optimization_v2.runtime import alias_code
    from pipeline_v2.optimization_v2.common import implementation
    full = read_json(ROOT / 'pipeline_v2/artifacts/m3_full_train_20261108_v1/manifest.json')
    tokenizer = PinnedTokenizer(ROOT, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    code = alias_code(implementation())
    evidence = {paths[0].relative_to(ROOT).as_posix(): digest(paths[0]),
                (JOURNAL / 'retrieval-inventory.json').relative_to(ROOT).as_posix(): digest(JOURNAL / 'retrieval-inventory.json')}
    calls = []
    for folder in sorted((JOURNAL / 'effects').iterdir()):
        assert folder.is_dir()
        calls.append(read_json(folder / 'submission.json')['call_id'])
        for name in ('admission.json', 'submission.json', 'raw.json', 'receipt.json'):
            path = folder / name
            evidence[path.relative_to(ROOT).as_posix()] = digest(path)
    assert len(calls) == len(set(calls)) == 51
    ranks = []
    for row in inventory['inventory']:
        assert sha256(row['text'].encode()).hexdigest() == row['query_sha256']
        effect = 'emb-' + row['query_sha256'][:32]
        raw = read_json(JOURNAL / 'effects' / effect / 'raw.json')
        vectors = validate_response(raw, [row['text']], 'query', full['profile'], tokenizer, code)
        assert len(vectors) == 1
        path = JOURNAL / 'retrieval' / (row['query_sha256'] + '.json')
        result = read_json(path)
        assert result['query'] == row and result['plan_sha256'] == fingerprint(plan)
        assert result['embedding_raw_sha256'] == fingerprint(raw) and result['snapshot'] == inventory['snapshot']
        for group in result['groups'].values():
            for hits in group['channels'].values():
                assert len(hits) == len({h['case_id'] for h in hits}) == 100
                assert not any(h['case_id'] == '053591.txt' for h in hits)
                assert all(a['score'] >= b['score'] for a, b in zip(hits, hits[1:]))
            if group['target_ranks']:
                ranks.append({'query_sha256': row['query_sha256'], 'ranks': group['target_ranks']})
        assert result in saved['retrieval']['results']
        evidence[path.relative_to(ROOT).as_posix()] = digest(path)
    assert len(saved['retrieval']['results']) == len(inventory['inventory']) == 18
    repetitions = {}
    for row in regenerated['rows']:
        value = {k: row.get(k) for k in ('status', 'output', 'input_tokens', 'output_tokens', 'binding')}
        repetitions.setdefault((row['packet_id'], row['arm']), []).append(value)
    assert len(repetitions) == 16 and all(len(v) == 2 and v[0] == v[1] for v in repetitions.values())
    old = ROOT / 'cache/cm4-fullcase-retirement/cpu-qwen38-053591-gatefix-20261205-01'
    archive, receipt = read_json(old / 'archive.json'), read_json(old / 'release-receipt.json')
    assert receipt['archive_sha256'] == fingerprint(archive)
    assert receipt['status'] == 'FULLCASE_INTERRUPTED_OWNER_RELEASED' and receipt['owner_after'] is None
    assert receipt['usage'] == archive['result']['usage'] and archive['result']['administrative_status'] == 'INTERRUPTED'
    assert receipt['usage']['raw_descriptors_validated'] == 653 and len(receipt['usage']['rows']) == 654
    assert Counter(r['component'] for r in receipt['usage']['rows']) == {'controller': 588, 'helper': 66}
    for name in ('archive.json', 'release-receipt.json'):
        path = old / name
        evidence[path.relative_to(ROOT).as_posix()] = digest(path)
    result = {'status': 'LOCAL_ARTIFACT_VERIFICATION_PASS', 'new_provider_calls': 0,
        'live_remote_reverification': False, 'controller_recomputed_matches': True,
        'controller_statuses': dict(Counter(r['status'] for r in regenerated['rows'])),
        'distinct_saved_call_ids': len(calls), 'verified_embeddings': 18, 'verified_retrieval_files': 18,
        'retrieval_scores_recomputed': False,
        'retirement_archive_and_receipt_binding': 'PASS', 'repeat_pairs_identical': 16,
        'controller_usage': {k: regenerated[k] for k in ('known_input_tokens', 'known_output_tokens', 'known_provider_seconds')},
        'embedding_usage': regenerated['embedding_usage'], 'target_ranks': ranks,
        'artifact_pins': evidence}
    target = OUT / 'VALIDATION.json'
    if target.exists():
        assert read_json(target) == result
    else:
        write_once(target, result)
    print(json.dumps({k: v for k, v in result.items() if k not in ('artifact_pins', 'embedding_usage', 'target_ranks')}))


if __name__ == '__main__':
    main()
