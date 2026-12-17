"""Gold is read after a frozen receipt snapshot and never enters execution."""
from collections import defaultdict
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import select_baseline_shortlist
from .contracts import validate, logical_id, read
from .engine import locked, connect, status, managed
from .transport import durable

def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0

def gold_ranks(ranking, labels):
    """First passage rank for each gold candidate case, before case deduplication."""
    ranks = {}
    for rank, passage in enumerate(ranking.ranked_passages, 1):
        if passage['case_id'] in labels:
            ranks.setdefault(passage['case_id'], rank)
    return ranks

@managed
def evaluate(bundle, root, gold_path):
    validate(bundle)
    available = {}
    with locked(root):
        db = connect(root, bundle)
        journal = db.execute('SELECT * FROM attempts').fetchall()
        aliases = db.execute('SELECT * FROM aliases').fetchall()
        success = {row['logical']: row for row in journal if row['state'] == 'SUCCESS'}
        by_attempt = {row['id']: row for row in journal}
        for alias in aliases:
            success[alias['logical']] = by_attempt[alias['source_attempt']]
        for arm in bundle['arms']:
            row = success.get(logical_id(arm, bundle['scorer']))
            if row is None:
                continue
            result = read(root / 'attempts' / row['id'] / 'raw_receipt.json')
            ranking = select_baseline_shortlist([dict(passage, score=score) for passage, score in zip(arm['passages'], result['scores'])], review_limit=10)
            available[arm['run_id'], arm['query_case_id'], arm['search_query_id'], arm['variant']] = (arm, ranking)
        snapshot = {'journal': [dict(row) for row in journal], 'aliases': [dict(row) for row in aliases]}
        seal = fingerprint(snapshot)
        path = root / 'evaluations' / ('results-' + seal + '.json')
        if not path.exists():
            durable(path, snapshot)
        elif read(path) != snapshot:
            raise ValueError('Result snapshot corruption')
        db.close()
    gold = read(gold_path) if not isinstance(gold_path, dict) else gold_path
    gold_binding = fingerprint(gold)
    gold_source_sha256 = None if isinstance(gold_path, dict) else sha256(gold_path.read_bytes()).hexdigest()
    groups = defaultdict(list)
    for arm in bundle['arms']:
        if arm['variant'] == 'BASELINE':
            groups[arm.get('cohort', 'UNSPECIFIED')].append(arm)
    summaries, all_search, all_cases = ([], [], [])
    for cohort, bases in groups.items():
        for variant in ('PROPOSITION', 'CONTEXT'):
            if not any((a['variant'] == variant and a.get('cohort', 'UNSPECIFIED') == cohort for a in bundle['arms'])):
                continue
            pairs, missing = ([], [])
            for base in bases:
                scope = (base['run_id'], base['query_case_id'], base['search_query_id'])
                left, right = (available.get(scope + ('BASELINE',)), available.get(scope + (variant,)))
                if left is None or right is None:
                    missing.append(scope)
                else:
                    pairs.append((left, right))
            if missing:
                summaries.append({'cohort': cohort, 'variant': variant, 'status': 'UNPAIRED', 'missing': missing, 'complete_search_query_pairs': len(pairs), 'expected_search_query_pairs': len(bases), 'winner': None, 'eligible_quality_gain': False})
                continue
            unions = defaultdict(lambda: {'base': set(), 'variant': set(), 'pool': set(), 'paths': {}})
            deltas, search_rows = ([], [])
            reciprocal = {'base': [], 'variant': []}
            pool_reciprocal = {'base': [], 'variant': []}
            review_pairs = {'base': 0, 'variant': 0}
            review_hits = {'base': 0, 'variant': 0}
            for (base, baseline), (changed, proposed) in pairs:
                labels = set(gold[base['query_case_id']])
                pool = {p['case_id'] for p in base['passages']}
                union = unions[base['run_id'], base['query_case_id']]
                union['base'].update(baseline.candidate_case_ids)
                union['variant'].update(proposed.candidate_case_ids)
                union['pool'].update(pool)
                ranks = {'base': gold_ranks(baseline, labels), 'variant': gold_ranks(proposed, labels)}
                orders = {side: {p['hit_ref']: rank for rank, p in enumerate(ranking.ranked_passages, 1)} for side, ranking in (('base', baseline), ('variant', proposed))}
                baseline_refs = [p['hit_ref'] for p in baseline.hits]
                variant_refs = [p['hit_ref'] for p in proposed.hits]
                identical = base['query_sha256'] == changed['query_sha256']
                row = {'cohort': cohort, 'variant': variant, 'run_id': base['run_id'], 'query_case_id': base['query_case_id'], 'search_query_id': base['search_query_id'], 'rank_delta': {ref: orders['base'][ref] - orders['variant'][ref] for ref in orders['base']}, 'baseline_refs': baseline_refs, 'variant_refs': variant_refs, 'baseline_shortlist_gold': sorted(set(baseline.candidate_case_ids) & labels), 'variant_shortlist_gold': sorted(set(proposed.candidate_case_ids) & labels), 'identical_control': identical, 'identical_control_drift': identical and orders['base'] != orders['variant'], 'baseline_drift': 'UNKNOWN_NO_VERIFIED_HISTORICAL_SCORE_REUSE', 'gold_paths': []}
                for candidate in sorted(labels):
                    br, vr = (ranks['base'].get(candidate), ranks['variant'].get(candidate))
                    path_row = {'candidate_case_id': candidate, 'in_pool': candidate in pool, 'baseline_rank': br, 'variant_rank': vr, 'baseline_top10': br is not None and br <= 10, 'variant_top10': vr is not None and vr <= 10, 'rank_delta': br - vr if br is not None and vr is not None else None}
                    row['gold_paths'].append(path_row)
                    aggregate = union['paths'].setdefault(candidate, {'baseline_rank': None, 'variant_rank': None})
                    for side, rank in (('baseline_rank', br), ('variant_rank', vr)):
                        if rank is not None and (aggregate[side] is None or rank < aggregate[side]):
                            aggregate[side] = rank
                search_rows.append(row)
                deltas.append(row)
                for side, ranking in (('base', baseline), ('variant', proposed)):
                    first = min(ranks[side].values(), default=None)
                    rr = 1 / first if first else 0
                    reciprocal[side].append(rr)
                    if labels & pool:
                        pool_reciprocal[side].append(rr)
                    review_pairs[side] += len(ranking.candidate_case_ids)
                    review_hits[side] += len(ranking.hits)
            case_rows = []
            for (run, case), union in unions.items():
                labels = set(gold[case])
                baseline_gold, variant_gold = (union['base'] & labels, union['variant'] & labels)
                paths = [dict(candidate_case_id=candidate, in_pool=candidate in union['pool'], **ranks) for candidate, ranks in sorted(union['paths'].items())]
                for path_row in paths:
                    path_row['baseline_top10'] = path_row['baseline_rank'] is not None and path_row['baseline_rank'] <= 10
                    path_row['variant_top10'] = path_row['variant_rank'] is not None and path_row['variant_rank'] <= 10
                case_rows.append({'cohort': cohort, 'variant': variant, 'run_id': run, 'query_case_id': case, 'gold': len(labels), 'pool_gold': len(labels & union['pool']), 'baseline_gold': len(baseline_gold), 'variant_gold': len(variant_gold), 'baseline_shortlist_gold': sorted(baseline_gold), 'variant_shortlist_gold': sorted(variant_gold), 'gained': sorted(variant_gold - baseline_gold), 'lost': sorted(baseline_gold - variant_gold), 'gold_paths': paths})
            denominator = sum((row['gold'] for row in case_rows))
            pool_count = sum((row['pool_gold'] for row in case_rows))
            known = [row for row in case_rows if row['gold']]
            summary = {'cohort': cohort, 'variant': variant, 'status': 'CENSORED' if bases[0]['cohort_censored'] else 'PAIRED', 'query_cases': case_rows, 'paired_rank_delta': deltas, 'complete_search_query_pairs': len(pairs), 'expected_search_query_pairs': len(bases), 'baseline_recall_micro': ratio(sum((row['baseline_gold'] for row in case_rows)), denominator), 'variant_recall_micro': ratio(sum((row['variant_gold'] for row in case_rows)), denominator), 'baseline_recall_macro': ratio(sum((ratio(row['baseline_gold'], row['gold']) for row in case_rows)), len(case_rows)), 'variant_recall_macro': ratio(sum((ratio(row['variant_gold'], row['gold']) for row in case_rows)), len(case_rows)), 'baseline_conditional_pool_recall': ratio(sum((row['baseline_gold'] for row in case_rows)), pool_count), 'variant_conditional_pool_recall': ratio(sum((row['variant_gold'] for row in case_rows)), pool_count), 'mrr': {side: ratio(sum(values), len(values)) for side, values in reciprocal.items()}, 'mrr_gold_in_pool': {side: ratio(sum(values), len(values)) for side, values in pool_reciprocal.items()}, 'review_pairs': review_pairs, 'review_hits': review_hits, 'winner': None, 'identical_controls': sum((row['identical_control'] for row in search_rows)), 'identical_control_drift': any((row['identical_control_drift'] for row in search_rows)), 'baseline_drift': 'UNKNOWN_NO_VERIFIED_HISTORICAL_SCORE_REUSE', 'eligible_quality_gain': not bases[0]['cohort_censored'] and (not any((row['lost'] for row in case_rows))) and any((row['gained'] for row in case_rows)) and (not any((row['identical_control_drift'] for row in search_rows)))}
            summaries.append(summary)
            all_search.extend(search_rows)
            all_cases.extend(case_rows)
    return {'results_binding': seal, 'gold_binding': gold_binding, 'gold_source_sha256': gold_source_sha256, 'cohorts': summaries, 'cohort_summary': summaries, 'per_search_query': all_search, 'per_query_case': all_cases, 'accounting': status(bundle, root), 'new_final_f1': 'UNKNOWN'}
