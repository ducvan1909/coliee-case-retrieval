"""R2.1 read-only replay of P1 against raw events and frozen AG selections.

Selection never receives labels/verdicts. This is reconstructed finish replay,
not a new retrieval, campaign preparation, or authorization to resume.
"""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import csv
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    select_baseline_shortlist, ShortlistScope, bind_baseline_shortlist, select_p1_evidence)
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.agent_harness.contracts import fingerprint


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_search_queries(artifact_root):
    audit = artifact_root / 'pipeline_v2/reviews'
    inventory_path = audit / 'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
    frozen_path = audit / 'cm4_passage_evidence_audit_20261216/RESULTS/frozen_selections.json'
    inventory = r1.read_json(inventory_path)
    frozen = r1.read_json(frozen_path)['selections_by_policy']['B4a_P1']
    input_hashes = {str(p): sha256(p.read_bytes()).hexdigest() for p in (inventory_path, frozen_path)}
    for record in inventory:
        group = r1.cohort(record)
        if group is None:
            continue
        db = Path(record['case_dir']) / 'work/native/session/events.sqlite3'
        seqs = [sq['event_result_seq'] for sq in record['search_queries']]
        placeholders = ','.join('?' for _ in seqs)
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True) as connection:
            events = {seq: (aid, json.loads(result)) for seq, aid, result in connection.execute(
                "SELECT seq,json_extract(record,'$.action_id'),json_extract(record,'$.result') "
                f"FROM events WHERE seq IN ({placeholders})", seqs)}
        frozen_sqs = {sq['search_query_id']: sq for sq in frozen[record['run_id']+'||'+record['query_case']]}
        for sq in record['search_queries']:
            aid, result = events[sq['event_result_seq']]
            if aid != sq['search_query_id']:
                raise ValueError('Historical action ID mismatch at '+str(db))
            yield group, record, sq, result, frozen_sqs[aid], input_hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    wall, cpu = time.perf_counter(), time.process_time()
    rows, failures = [], []
    totals, passages = Counter(), Counter()
    input_hashes = {}
    dual = DualSearch(r1.forbidden)
    for group, record, sq, result, frozen, input_hashes in load_search_queries(args.artifact_root):
        obs = result['observation']
        prepared, scores = r1.reconstruct(obs)
        scored = deepcopy(prepared['passages'])
        for row, score in zip(scored, scores):
            row['score'] = score
        baseline = select_baseline_shortlist(scored, review_limit=10)
        scope = ShortlistScope(record['run_id'], record['query_case'], sq['search_query_id'], prepared['binding'])
        bound = bind_baseline_shortlist(baseline, scope=scope, review_limit=10)
        before = deepcopy(bound)
        all_kept = select_p1_evidence(bound, baseline.candidate_case_ids, scope=scope)
        retained = frozen['selected_candidates']
        selected = select_p1_evidence(bound, retained, scope=scope)
        expected_hits = [hit for hit in baseline.hits if hit['case_id'] in retained]
        checks = {
            'b0_observation': dual.finish(prepared, scores).observation == obs,
            'b0_candidates': list(baseline.candidate_case_ids) == result['candidates'],
            'b0_hits': baseline.hits == obs['hits'],
            'all_kept_output': all_kept == baseline,
            'all_kept_fingerprint': fingerprint(asdict(all_kept)) == fingerprint(asdict(baseline)),
            'p1_full_hits': selected.hits == expected_hits,
            'p1_candidate_order': list(selected.candidate_case_ids) == retained,
            'ag_ordered_refs': [hit['hit_ref'] for hit in selected.hits] == [hit['hit_ref'] for hit in frozen['selected_passages']],
            'immutable': before == bound,
        }
        diffs = [name for name, passed in checks.items() if not passed]
        if diffs:
            failures.append(dict(run_id=record['run_id'], search_query_id=sq['search_query_id'], checks=diffs))
        totals[group] += len(selected.candidate_case_ids)
        passages[group] += len(selected.hits)
        rows.append(dict(cohort=group, run_id=record['run_id'], query_case=record['query_case'],
                         search_query_id=sq['search_query_id'], event_seq=sq['event_result_seq'],
                         b0_pairs=len(baseline.candidate_case_ids), b0_hits=len(baseline.hits),
                         retained_pairs=len(selected.candidate_case_ids), p1_hits=len(selected.hits),
                         source_ranks='|'.join(str(hit['rank']) for hit in selected.hits),
                         ordered_refs_sha256=r1.digest([hit['hit_ref'] for hit in selected.hits]),
                         full_p1_sha256=fingerprint(asdict(selected)),
                         exact_match=not diffs, diff='|'.join(diffs) or 'NONE'))
    write_csv(args.output_dir/'R21_SELECTION_DIFF.csv', rows)
    summary = dict(checkpoint='R2.1', code_parent='b7d58c0653981006087ccc216fa2fabde19df9c4',
                   search_queries=len(rows), input_hashes=input_hashes, failures=failures,
                   p1_locked_ag_subset_pairs=dict(totals), p1_locked_ag_subset_hits=dict(passages),
                   all_kept_b0_pairs={g:sum(r['b0_pairs'] for r in rows if r['cohort']==g) for g in totals},
                   wall_s=time.perf_counter()-wall, cpu_s=time.process_time()-cpu,
                   new_provider_requests=0, new_helper_requests=0, new_tokens=0, new_cost=0,
                   limitation='Reconstructed finish and host scope attestation; raw source bytes and original preparation unavailable')
    if len(rows) != 86:
        failures.append({'unexpected_search_query_count':len(rows)})
    (args.output_dir/'R21_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
