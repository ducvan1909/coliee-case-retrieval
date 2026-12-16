"""Freeze pre-Review R2.3 selections before a separate evaluator reads labels.

Only raw SQLite events (read-only) supply scored passages. Preparation bindings
are reconstructed host attestations, not original preparations or authorization.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    ShortlistScope, bind_baseline_shortlist, select_baseline_shortlist, select_offline_shortlist)
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.reviews.cm4_quality_r2_3.expansion_policy import bind_scored_pool, select_expansion

CONFIG = {'seed': 'b4a_p1', 'variants': ['add_one', 'fill_slots'], 'hit_cap': 10,
          'candidate_pool_cap': 50, 'start_rank': 11, 'exclude': 'all_b0_candidate_cases'}


def _compact(selection):
    return {'hits': deepcopy(selection.hits),
            'candidate_case_ids': list(selection.candidate_case_ids),
            'evidence_hit_refs_by_candidate': deepcopy(selection.evidence_hit_refs_by_candidate)}


def _variant(selection):
    return {'seed': _compact(selection.seed), 'new_hits': selection.new_hits,
            'new_hit_source_ranks': list(selection.new_hit_source_ranks),
            'free_slots': selection.free_slots, 'status': selection.status}


def _load_result(record, sq):
    db = Path(record['case_dir']) / 'work/native/session/events.sqlite3'
    with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as connection:
        event = connection.execute(
            "SELECT json_extract(record,'$.action_id'),json_extract(record,'$.result') "
            'FROM events WHERE seq=?', (sq['event_result_seq'],)).fetchone()
    if event is None or event[0] != sq['search_query_id']:
        raise HarnessError('Historical search query event unavailable')
    return json.loads(event[1])


def run(artifact_root, output_dir):
    """Write fresh R23_SELECTIONS.json and R23_LOCK.json only under output_dir.

    Missing inputs produce UNKNOWN per search query. Baseline disagreement is
    MISMATCH and fails comparison. Output contains no labels, verdicts or usage.
    """
    artifact_root, output_dir = Path(artifact_root), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    selections_path, lock_path = output_dir/'R23_SELECTIONS.json', output_dir/'R23_LOCK.json'
    if selections_path.exists() or lock_path.exists():
        raise FileExistsError('Replay output already exists; choose a new output directory')
    started, cpu = time.perf_counter(), time.process_time()
    audit = artifact_root/'pipeline_v2/reviews'
    inventory_path = audit/'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
    frozen_path = audit/'cm4_passage_evidence_audit_20261216/RESULTS/frozen_selections.json'
    inventory = r1.read_json(inventory_path)
    try:
        frozen = r1.read_json(frozen_path)['selections_by_policy']['B4d_P1']
    except (OSError, ValueError, KeyError, TypeError):
        frozen = {}
    records = []
    for record in inventory:
        cohort = r1.cohort(record)
        if cohort is None:
            continue
        for sq in record['search_queries']:
            item = {'cohort': cohort, 'run_id': record['run_id'], 'query_case': record['query_case'],
                    'search_query_id': sq['search_query_id'], 'event_seq': sq['event_result_seq']}
            try:
                result = _load_result(record, sq)
                obs = result['observation']
                prepared, scores = r1.reconstruct(obs)
                rows = deepcopy(prepared['passages'])
                for row, score in zip(rows, scores):
                    row['score'] = score
                baseline = select_baseline_shortlist(rows, review_limit=10)
                scope = ShortlistScope(record['run_id'], record['query_case'],
                                       sq['search_query_id'], prepared['binding'])
                bound = bind_baseline_shortlist(baseline, scope=scope, review_limit=10)
                if (DualSearch(r1.forbidden).finish(prepared, scores).observation != obs
                        or list(baseline.candidate_case_ids) != result['candidates']):
                    item.update(status='MISMATCH', error_class='BaselineMismatch',
                                reason='Historical baseline comparison failed')
                else:
                    pool = bind_scored_pool(bound, baseline.ranked_passages, scope=scope)
                    seed = select_offline_shortlist(bound, scope=scope, policy='b4a_p1')
                    item.update(status='EVALUATED', scope=asdict(scope), pool_binding=pool.binding,
                                b0=_compact(baseline), seed=_compact(seed),
                                pool_index=[{**{key: row[key] for key in
                                    ('hit_ref', 'case_id', 'score', 'case_rank', 'source_hash', 'span_bytes', 'open_ref')},
                                    'source_rank': rank} for rank, row in enumerate(pool.passages, 1)],
                                variants={name: _variant(select_expansion(bound, pool, scope=scope, variant=name))
                                          for name in CONFIG['variants']})
            except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, HarnessError) as error:
                item.update(status='UNKNOWN', error_class=type(error).__name__,
                            reason='Pre-cut scored input unavailable or invalid')
            historical = next((entry for entry in frozen.get(record['run_id']+'||'+record['query_case'], [])
                               if entry['search_query_id'] == sq['search_query_id']), None)
            item['historical_b4d'] = ({'status': 'AVAILABLE',
                'selected_candidates': historical['selected_candidates'],
                'selected_passages': historical['selected_passages']} if historical else {'status': 'UNKNOWN'})
            item['selection_checksum'] = fingerprint(item)
            records.append(item)
    payload = {'config': CONFIG, 'records': records}
    with selections_path.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    hashes = {str(path): sha256(path.read_bytes()).hexdigest() for path in
              (inventory_path, Path(__file__), Path(__file__).with_name('expansion_policy.py'),
               ROOT/'pipeline_v2/experiments/context_manager_v2/shortlist_policy.py')}
    if frozen_path.exists():
        hashes[str(frozen_path)] = sha256(frozen_path.read_bytes()).hexdigest()
    lock = {'config': CONFIG, 'config_checksum': fingerprint(CONFIG), 'input_and_code_checksums': hashes,
            'selection_checksum': sha256(selections_path.read_bytes()).hexdigest(),
            'search_queries': len(records), 'statuses': {status: sum(r['status'] == status for r in records)
                for status in ('EVALUATED', 'UNKNOWN', 'MISMATCH')},
            'wall_s': time.perf_counter()-started, 'cpu_s': time.process_time()-cpu,
            'new_requests': 0, 'new_tokens': 0, 'new_cost': 0,
            'limitation': 'Reconstructed host binding; new hits do not grant read authority or prove bytes seen'}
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
    raise SystemExit(bool(summary['statuses']['MISMATCH']))
