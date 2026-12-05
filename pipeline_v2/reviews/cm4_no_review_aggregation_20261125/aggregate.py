"""Offline discovery diagnostic: frozen global MAX versus grouped-need RRF."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum, isfinite
from pathlib import Path
from time import perf_counter

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v1.core import write_once
from pipeline_v2.experiments.cm4_no_review import evaluate

VERSION = 'cm4-no-review-aggregation-diagnostic-v1'
RRF_K = 60
CUTS = (5, 10, 20)


def require(value, message):
    evaluate.require(value, message)


def read(path):
    return json.loads(Path(path).read_bytes())


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def mechanical_groups(permits):
    """Union exact locked-source duplicates and explicit recorded member overlap."""
    parent = {key: key for key in permits}

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a, b):
        a, b = find(a), find(b)
        parent[max(a, b)] = min(a, b)

    exact, members = {}, {}
    for key, permit in permits.items():
        decision = permit['decision']
        locked = permit['query_text']
        require(permit['query_sha256'] == sha256(locked.encode()).hexdigest(), 'Locked query hash differs')
        signature = (decision['source_hash'], locked, permit['query_sha256'])
        if signature in exact:
            union(key, exact[signature])
        exact[signature] = key
        refs = {key, *decision.get('group_members', [])}
        for ref in refs:
            if ref in members:
                union(key, members[ref])
            members[ref] = key
    grouped = {}
    for key in permits:
        grouped.setdefault(find(key), []).append(key)
    groups = []
    for keys in sorted(grouped.values(), key=lambda keys: sorted(keys)):
        keys = sorted(keys)
        groups.append({'group_id': 'need-group-' + fingerprint(keys)[:24], 'permit_ids': keys,
            'member_refs': sorted({ref for key in keys for ref in [key, *permits[key]['decision'].get('group_members', [])]}),
            'locked_query_sha256s': sorted({permits[key]['query_sha256'] for key in keys})})
    return groups


def competition_ranks(rows):
    ordered = sorted(rows, key=lambda row: (-row['score'], row['case_id']))
    previous, rank = None, None
    result = []
    for index, row in enumerate(ordered, 1):
        require(type(row['score']) in (int, float) and isfinite(row['score']), 'Invalid ranking score')
        if previous is None or row['score'] != previous:
            rank = index
        result.append({**row, 'rank': rank})
        previous = row['score']
    return result


def _permit_best(permit_id, permit, result):
    best = {}
    for hit in result['scored_passages']:
        require(hit['case_id'] in result['rerank_pool'], 'Scored passage outside rerank pool')
        require(type(hit['score']) in (int, float) and isfinite(hit['score']), 'Invalid passage score')
        record = {'case_id': hit['case_id'], 'score': hit['score'], 'permit_id': permit_id,
                  'source_query_sha256': permit['query_sha256'], 'source_query_text': permit['query_text'],
                  'a_source_hash': permit['decision']['source_hash'],
                  'a_primary_span_bytes': permit['decision']['proposition']['span_bytes'],
                  'hit': deepcopy(hit), 'retrieval_branches': result.get('retrieval_branches', {})}
        current = best.get(hit['case_id'])
        if current is None or (-record['score'], hit['hit_ref']) < (-current['score'], current['hit']['hit_ref']):
            best[hit['case_id']] = record
    return best


def aggregate_mode(permits, results, groups):
    require(set(permits) == set(results), 'Missing per-permit result')
    by_permit = {key: _permit_best(key, permits[key], results[key]) for key in permits}
    global_best, group_contributions = {}, {}
    for group in groups:
        group_best = {}
        for key in group['permit_ids']:
            for case, row in by_permit[key].items():
                for table in (global_best, group_best):
                    current = table.get(case)
                    if current is None or (-row['score'], row['permit_id'], row['hit']['hit_ref']) < (
                            -current['score'], current['permit_id'], current['hit']['hit_ref']):
                        table[case] = row
        ranked = competition_ranks(list(group_best.values()))
        for row in ranked:
            contribution = {'group_id': group['group_id'], 'permit_ids': group['permit_ids'],
                'rank': row['rank'], 'reranker_score': row['score'], 'rrf_contribution': 1 / (RRF_K + row['rank']),
                'winning_hit': row}
            group_contributions.setdefault(row['case_id'], []).append(contribution)
    max_rows = competition_ranks([{'case_id': case, 'score': row['score'], 'winning_hit': row,
        'contributions': [entry for entry in group_contributions[case]]} for case, row in global_best.items()])
    rrf_rows = competition_ranks([{'case_id': case, 'score': fsum(row['rrf_contribution'] for row in entries),
        'contributions': entries, 'winning_hit': min(entries, key=lambda row: (
            row['rank'], -row['reranker_score'], row['group_id']))['winning_hit']}
        for case, entries in group_contributions.items()])
    return {'global_max': max_rows, 'need_rrf': rrf_rows,
            'pool_cases': sorted({case for result in results.values() for case in result['rerank_pool']}),
            'scored_cases': sorted(global_best)}


def tie_boundary(rows, k, gold=None):
    selected = rows[:k]
    if not selected:
        return {'requested_k': k, 'selected_count': 0, 'boundary_score': None,
                'strictly_above': 0, 'boundary_tie_size': 0, 'slots_in_tie': 0,
                'cut_crosses_tie': False, **({'tp_min': 0, 'tp_max': 0} if gold is not None else {})}
    boundary = selected[-1]['score']
    above = [row for row in rows if row['score'] > boundary]
    tied = [row for row in rows if row['score'] == boundary]
    slots = len(selected) - len(above)
    value = {'requested_k': k, 'selected_count': len(selected), 'boundary_score': boundary,
        'strictly_above': len(above), 'boundary_tie_size': len(tied), 'slots_in_tie': slots,
        'cut_crosses_tie': slots < len(tied), 'boundary_cases': [row['case_id'] for row in tied]}
    if gold is not None:
        gold = set(gold)
        fixed = sum(row['case_id'] in gold for row in above)
        positive = sum(row['case_id'] in gold for row in tied)
        value.update(tp_min=fixed + max(0, slots - (len(tied) - positive)),
                     tp_max=fixed + min(slots, positive))
    return value


def _verify_input(run_dir, input_freeze):
    frozen = read(input_freeze)
    require(evaluate.freeze(run_dir) == frozen, 'Original run differs from its supplied freeze')
    return frozen


def build(root, run_dir, input_freeze, out_dir):
    started = perf_counter()
    root, run_dir = Path(root).resolve(), Path(run_dir).resolve()
    input_freeze, out_dir = Path(input_freeze).resolve(), Path(out_dir).resolve()
    require(not out_dir.exists(), 'Build requires a fresh output directory')
    require(not out_dir.is_relative_to(run_dir), 'Write aggregate artifacts outside the frozen run')
    config = {'version': VERSION, 'root': str(root), 'run_dir': str(run_dir), 'input_freeze': str(input_freeze),
        'input_freeze_sha256': file_hash(input_freeze), 'script_sha256': file_hash(__file__),
        'rrf_k': RRF_K, 'cuts': list(CUTS), 'methods': ['global_max', 'need_rrf'],
        'tie_rank_policy': 'competition_exact_score', 'final_tie_break': 'case_id_ascending',
        'group_policy': 'exact_locked_source_hash_text_query_hash_or_recorded_group_member_overlap',
        'gold_already_exposed': True, 'interpretation': 'discovery_diagnostic_not_blind',
        'new_provider_calls': 0}
    write_once(out_dir / 'config.json', config)  # fixed before rankings or labels
    frozen = _verify_input(run_dir, input_freeze)
    survey = read(run_dir / 'survey.json')
    permits = survey['closure']['permits']
    groups = mechanical_groups(permits)
    modes = {}
    for mode in ('single', 'dual'):
        results = {key: evaluate.query_result(run_dir, key, mode) for key in permits}
        modes[mode] = aggregate_mode(permits, results, groups)
        for method in config['methods']:
            rows = modes[mode][method]
            modes[mode][method + '_metadata'] = {'cases': len(rows),
                'tied_score_groups': len({row['score'] for row in rows if sum(
                    other['score'] == row['score'] for other in rows) > 1}),
                'boundaries': {str(k): tie_boundary(rows, k) for k in CUTS}}
    rankings = {'version': VERSION, 'query_id': frozen['query_id'], 'permit_count': len(permits),
        'group_count': len(groups), 'groups': groups, 'modes': modes, 'gold_read': False,
        'new_provider_calls': 0, 'offline_build_seconds': perf_counter() - started,
        'original_usage_separate': read(run_dir / 'summary.json')}
    write_once(out_dir / 'rankings.json', rankings)
    _verify_input(run_dir, input_freeze)
    seal = {'version': VERSION, 'config_sha256': file_hash(out_dir / 'config.json'),
            'rankings_sha256': file_hash(out_dir / 'rankings.json'),
            'input_freeze_sha256': file_hash(input_freeze), 'gold_opened_by_build': False,
            'gold_already_exposed': True, 'new_provider_calls': 0}
    write_once(out_dir / 'seal.json', seal)
    return {'output': str(out_dir), 'groups': len(groups), 'permits': len(permits), 'new_provider_calls': 0}


def score(out_dir, root):
    started = perf_counter()
    out_dir = Path(out_dir).resolve()
    config, seal = read(out_dir / 'config.json'), read(out_dir / 'seal.json')
    require(config['version'] == seal['version'] == VERSION, 'Aggregate artifact version differs')
    require(file_hash(out_dir / 'config.json') == seal['config_sha256']
            and file_hash(out_dir / 'rankings.json') == seal['rankings_sha256']
            and file_hash(config['input_freeze']) == seal['input_freeze_sha256'] == config['input_freeze_sha256']
            and file_hash(__file__) == config['script_sha256'], 'Aggregate seal or script changed')
    _verify_input(config['run_dir'], config['input_freeze'])
    rankings = read(out_dir / 'rankings.json')
    label_bytes = (Path(root).resolve() / evaluate.LABELS).read_bytes()  # first explicit label read
    gold = json.loads(label_bytes)[rankings['query_id']]
    require(isinstance(gold, list) and all(isinstance(case, str) for case in gold), 'Unexpected evaluator labels')
    modes = {}
    for mode in ('single', 'dual'):
        ranked_mode = rankings['modes'][mode]
        methods = {}
        for method in config['methods']:
            rows = ranked_mode[method]
            methods[method] = {'at_k': {str(k): {**evaluate.metric([row['case_id'] for row in rows[:k]], gold),
                'tie_boundary': tie_boundary(rows, k, gold)} for k in config['cuts']},
                'gold_ranks': {case: next(({'rank': row['rank'], 'ordinal_position': i,
                    'score': row['score']} for i, row in enumerate(rows, 1) if row['case_id'] == case), None)
                    for case in sorted(set(gold))},
                'first_false_positive': next((row for row in rows if row['case_id'] not in gold), None)}
        modes[mode] = {'methods': methods, 'pool': evaluate.metric(ranked_mode['pool_cases'], gold),
                       'scored': evaluate.metric(ranked_mode['scored_cases'], gold)}
    result = {'version': VERSION, 'query_id': rankings['query_id'], 'query_denominator': 1,
        'gold_already_exposed': True, 'interpretation': 'discovery_diagnostic_not_blind',
        'labels_sha256': sha256(label_bytes).hexdigest(), 'seal_sha256': file_hash(out_dir / 'seal.json'),
        'permit_count': rankings['permit_count'], 'group_count': rankings['group_count'],
        'groups': rankings['groups'], 'modes': modes, 'new_provider_calls': 0,
        'offline_score_seconds': perf_counter() - started,
        'limits': 'One exposed discovery case; scores are retrieval diagnostics, not verified citations. '
                  'Missing cases contribute nothing to RRF; tied final scores are ordered by case ID without gold.'}
    write_once(out_dir / 'metrics.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build_parser = sub.add_parser('build')
    build_parser.add_argument('--run-dir', type=Path, required=True)
    build_parser.add_argument('--input-freeze', type=Path, required=True)
    for command in (build_parser, sub.add_parser('score')):
        command.add_argument('--out-dir', type=Path, required=True)
        command.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = build(args.root, args.run_dir, args.input_freeze, args.out_dir) if args.command == 'build' else score(args.out_dir, args.root)
    print(json.dumps({'command': args.command, 'output': str(args.out_dir),
                      'new_provider_calls': result['new_provider_calls']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
