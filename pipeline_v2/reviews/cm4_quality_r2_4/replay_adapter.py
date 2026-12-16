"""Fresh read-only R2.4 selection freeze; labels and cost evaluation are separate."""
import argparse
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    ShortlistScope, select_baseline_shortlist, bind_baseline_shortlist)
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.reviews.cm4_quality_r2_3 import replay_adapter as r23
from pipeline_v2.reviews.cm4_quality_r2_3.expansion_policy import bind_scored_pool
from pipeline_v2.reviews.cm4_quality_r2_4.budget_policy import (
    CONFIG, build_query_input, sequential_step, allocate_foresight, measure_tradeoff,
    validate_pre_review_input)


def _serialize(selection):
    hits = deepcopy(selection.seed.hits)
    for group in selection.added_groups:
        hits.extend(deepcopy(group['hits']))
    return {'seed': r23._compact(selection.seed), 'added_groups': deepcopy(selection.added_groups),
            'trace': deepcopy(selection.trace), 'status': selection.status, 'selected_hits': hits,
            'candidate_case_ids': list(dict.fromkeys(hit['case_id'] for hit in hits))}


def _input(record, sq, expected):
    result = r23._load_result(record, sq)
    prepared, scores = r1.reconstruct(result['observation'])
    rows = deepcopy(prepared['passages'])
    for row, score in zip(rows, scores):
        row['score'] = score
    baseline = select_baseline_shortlist(rows, review_limit=10)
    scope = ShortlistScope(record['run_id'], record['query_case'], sq['search_query_id'], prepared['binding'])
    bound = bind_baseline_shortlist(baseline, scope=scope, review_limit=10)
    if fingerprint(r23._compact(baseline)) != fingerprint(expected['b0']):
        raise HarnessError('Reconstructed baseline comparison changed')
    pool = bind_scored_pool(bound, baseline.ranked_passages, scope=scope)
    return build_query_input(bound, pool, scope=scope, event_seq=sq['event_result_seq'])


def run(artifact_root, output_dir):
    artifact_root, output_dir = Path(artifact_root), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    selection_path, lock_path = output_dir/'R24_SELECTIONS.json', output_dir/'R24_LOCK.json'
    if selection_path.exists() or lock_path.exists() or (output_dir/'comparators').exists():
        raise FileExistsError('Choose a fresh R2.4 output directory')
    wall, cpu = time.perf_counter(), time.process_time()
    comparator_lock = r23.run(artifact_root, output_dir/'comparators')
    comparator_path = output_dir/'comparators/R23_SELECTIONS.json'
    records = r1.read_json(comparator_path)['records']
    for index, item in enumerate(records):
        try:
            validate_pre_review_input(item)
        except HarnessError:
            records[index] = {**{key: item[key] for key in
                ('cohort', 'run_id', 'query_case', 'search_query_id', 'event_seq')},
                'status': 'UNKNOWN', 'error_class': 'HarnessError',
                'reason': 'Pre-Review comparator input unavailable or invalid'}
    inventory_path = artifact_root/'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
    inventory = r1.read_json(inventory_path)
    source = {(record['run_id'], record['query_case'], sq['search_query_id']): (record, sq)
              for record in inventory if r1.cohort(record) is not None for sq in record['search_queries']}
    groups = defaultdict(list)
    for item in records:
        groups[item['run_id'], item['query_case']].append(item)
    for items in groups.values():
        items.sort(key=lambda item: item['event_seq'])
        inputs = []
        error_class = None
        for item in items:
            if item['status'] != 'EVALUATED':
                error_class = 'UnavailableQueryCasePrefix'
                break
            try:
                record, sq = source[item['run_id'], item['query_case'], item['search_query_id']]
                inputs.append(_input(record, sq, item))
            except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, HarnessError) as error:
                error_class = type(error).__name__
                break
        if error_class:
            for item in items:
                item['budget_modes'] = {'status': 'UNKNOWN', 'error_class': error_class,
                                        'reason': 'Complete valid query case input unavailable'}
                item['tradeoff'] = {'status': 'UNKNOWN', 'removed_refs': [], 'eligible_positive_gate': False}
            continue
        for item in items:
            item['budget_modes'] = {'sequential': {}, 'foresight': {}}
        for variant in CONFIG['variants']:
            state = None
            for item, query in zip(items, inputs):
                selected, state = sequential_step(query, state, variant=variant)
                serialized = _serialize(selected)
                serialized['trace']['checkpoint_binding'] = state['binding']
                item['budget_modes']['sequential'][variant] = serialized
            for item, selected in zip(items, allocate_foresight(inputs, variant=variant)):
                item['budget_modes']['foresight'][variant] = _serialize(selected)
        for item, query in zip(items, inputs):
            item['tradeoff'] = measure_tradeoff(query)
    for item in records:
        item.pop('selection_checksum', None)
        item['selection_checksum'] = fingerprint(item)
    with selection_path.open('x', encoding='utf-8') as stream:
        json.dump({'config': CONFIG, 'records': records}, stream, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    paths = [Path(__file__), Path(__file__).with_name('budget_policy.py'),
             ROOT/'pipeline_v2/reviews/cm4_quality_r2_3/expansion_policy.py',
             ROOT/'pipeline_v2/reviews/cm4_quality_r2_3/replay_adapter.py',
             ROOT/'pipeline_v2/experiments/context_manager_v2/shortlist_policy.py', inventory_path]
    lock = {'config': CONFIG, 'config_checksum': fingerprint(CONFIG),
            'input_and_code_checksums': {str(path): sha256(path.read_bytes()).hexdigest() for path in paths},
            'comparator_lock': comparator_lock,
            'comparator_selection_checksum': sha256(comparator_path.read_bytes()).hexdigest(),
            'selection_checksum': sha256(selection_path.read_bytes()).hexdigest(),
            'search_queries': len(records), 'budget_unknown_search_queries': sum(
                item['budget_modes'].get('status') == 'UNKNOWN' for item in records),
            'comparator_mismatches': comparator_lock['statuses']['MISMATCH'],
            'wall_s': time.perf_counter()-wall, 'cpu_s': time.process_time()-cpu,
            'new_requests': 0, 'new_tokens': 0, 'new_cost': 0,
            'limitations': ['Fixed historical search query replay; future generation may depend on prior decisions',
                            'Foresight requires all scores; runtime currently interleaves retrieval and Review',
                            'New passage permission, fitted bytes, verdict and cost remain UNKNOWN']}
    with lock_path.open('x', encoding='utf-8') as stream:
        json.dump(lock, stream, indent=2)
    return lock


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).parent/'RESULTS')
    args = parser.parse_args()
    summary = run(args.artifact_root, args.output_dir)
    print(json.dumps(summary, indent=2))
    raise SystemExit(bool(summary['comparator_mismatches']))
