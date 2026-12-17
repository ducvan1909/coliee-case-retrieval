"""Summaries and historical cost joins, evaluator only. No policy or external calls."""
import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent

def rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))

def run(pack):
    records = json.loads(pack.read_text(encoding='utf-8'))['records']
    agg = rows(HERE / 'CANDIDATE_AGGREGATION.csv')
    red = [r for r in rows(HERE / 'QUERY_REDUNDANCY.csv') if r['scope'] == 'SEARCH_QUERY']
    costs = rows(HERE.parent / 'cm4_quality_r2/R22_PAIR_COSTS.csv')
    cost_groups = defaultdict(list)
    for row in costs:
        cost_groups[row['cohort'], row['run_id'], row['query_case'], row['search_query_id']].append(row)
    cost_rows, summary, deltas = [], {}, []
    for row in red:
        ids = {k: row[k] for k in ('cohort', 'run_id', 'query_case', 'search_query_id')}
        group = cost_groups[tuple(ids.values())]
        if not group:
            raise ValueError('Missing historical pair-cost group; must not substitute zero: ' + str(ids))
        cost_rows.append(dict(**ids, status='REPLAYED_R22_ATTRIBUTION',
            marginal_pool_gold=row['marginal_pool_gold'], loo_gold_lost=row['loo_gold_lost'],
            known_cost_usd=str(sum((Decimal(r['known_cost_usd']) for r in group), Decimal(0))),
            **{k: sum(int(r[k]) for r in group) for k in ('logical_requests', 'physical_attempts', 'retry_attempts',
               'unknown_cost_attempts', 'input_tokens_known', 'output_tokens_known')},
            transport_ms_sum=sum(float(r['transport_ms_sum']) for r in group),
            cost_scope='PAIR_OPEN_AND_REVIEW_ONLY_EXCLUDES_SHARED_NAV_HELPER_BILLING',
            causal_savings='UNKNOWN_NO_COUNTERFACTUAL_EXECUTION'))
    for cohort in sorted({r['cohort'] for r in records}):
        rs = [r for r in records if r['cohort'] == cohort]
        sq = [r for r in agg if r['cohort'] == cohort and r['scope'] == 'SEARCH_QUERY']
        rd = [r for r in red if r['cohort'] == cohort]
        cs = [r for r in cost_rows if r['cohort'] == cohort]
        methods = sorted({r['method'] for r in sq})
        summary[cohort] = dict(search_queries=len(rs), pairs=sum(len(r['candidates']) for r in rs),
            hits=sum(len(r['observation']['hits']) for r in rs), scored_passages=sum(len(r['scored_passages']) for r in rs),
            exact_query_duplicates=sum(r['exact_query_duplicate'] == 'True' for r in rd),
            same_need_duplicates=sum(r['same_need_duplicate'] == 'True' for r in rd),
            zero_marginal_pool_gold_queries=sum(int(r['marginal_pool_gold']) == 0 for r in rd),
            loo_with_gold_loss_queries=sum(bool(r['loo_gold_lost']) for r in rd),
            known_pair_cost_usd=str(sum((Decimal(r['known_cost_usd']) for r in cs), Decimal(0))),
            known_pair_cost_zero_marginal_gold_usd=str(sum((Decimal(r['known_cost_usd']) for r in cs if int(r['marginal_pool_gold']) == 0), Decimal(0))),
            mrr_first_gold_macro_search_queries={m:sum(float(r['reciprocal_rank_first_gold']) for r in sq if r['method'] == m) /
                len([r for r in sq if r['method'] == m]) for m in methods})
    by_case = defaultdict(list)
    for record in records: by_case[record['run_id'], record['query_case']].append(record)
    for key, rs in by_case.items():
        baseline = {case for r in rs for case in r['candidates']}; gold = set(rs[0]['gold'])
        for method in sorted({r['method'] for r in agg if r['scope'] == 'SEARCH_QUERY'}):
            method_rows = [r for r in agg if (r['run_id'], r['query_case']) == key and r['scope'] == 'SEARCH_QUERY' and r['method'] == method]
            selected = {case for r in method_rows for case in r['candidate_order'].split('|')[:10] if case}
            deltas.append(dict(cohort=rs[0]['cohort'], run_id=key[0], query_case=key[1], method=method, k=10,
                gold_gained='|'.join(sorted((selected - baseline) & gold)), gold_lost='|'.join(sorted((baseline - selected) & gold)),
                unique_candidate_gain=len(selected-baseline), unique_candidate_loss=len(baseline-selected),
                evidence_effect='SEE_AGGREGATION_HIT_COUNTS_DELIVERY_AND_VERDICTS_UNKNOWN'))
    for name, data in [('QUERY_COSTS', cost_rows), ('AGGREGATION_GOLD_DELTA', deltas)]:
        with (HERE / (name+'.csv')).open('w', encoding='utf-8', newline='') as stream:
            writer=csv.DictWriter(stream, fieldnames=list(data[0])); writer.writeheader(); writer.writerows(data)
    (HERE/'SUMMARY_METRICS.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    return summary

if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--pack', type=Path, required=True)
    print(json.dumps(run(parser.parse_args().pack), indent=2))
