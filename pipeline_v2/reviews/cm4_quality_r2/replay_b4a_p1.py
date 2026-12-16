"""Offline B4a + P1 replay. Labels/outcomes evaluated only after selection lock."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2 import replay_evidence as r21
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    ShortlistScope, select_baseline_shortlist, bind_baseline_shortlist, select_offline_shortlist)
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.agent_harness.contracts import fingerprint


def run(artifact_root, output_dir):
    output_dir.mkdir(parents=True,exist_ok=True)
    wall,cpu=time.perf_counter(),time.process_time()
    rows,failures,locked=[],[],[]
    pairs,hits,b0_pairs=Counter(),Counter(),Counter()
    dual=DualSearch(r1.forbidden)
    for group,record,sq,result,frozen,input_hashes in r21.load_search_queries(artifact_root):
        obs=result['observation']
        prepared,scores=r1.reconstruct(obs)
        passages=deepcopy(prepared['passages'])
        for passage,score in zip(passages,scores): passage['score']=score
        baseline=select_baseline_shortlist(passages,review_limit=10)
        scope=ShortlistScope(record['run_id'],record['query_case'],sq['search_query_id'],prepared['binding'])
        bound=bind_baseline_shortlist(baseline,scope=scope,review_limit=10)
        before=deepcopy(bound)
        default=select_offline_shortlist(bound,scope=scope)
        selected=select_offline_shortlist(bound,scope=scope,policy='b4a_p1')
        retained=set(selected.candidate_case_ids)
        checks={
            'runtime_b0_observation':dual.finish(prepared,scores).observation==obs,
            'runtime_b0_candidates':list(default.candidate_case_ids)==result['candidates'],
            'offline_default_b0':default==baseline,
            'ag_candidate_order':list(selected.candidate_case_ids)==frozen['selected_candidates'],
            'ag_hit_refs':[h['hit_ref'] for h in selected.hits]==[h['hit_ref'] for h in frozen['selected_passages']],
            'all_retained_b0_fields':selected.hits==[h for h in baseline.hits if h['case_id'] in retained],
            'cap10':len(selected.hits)<=10,
            'immutable':before==bound,
        }
        diffs=[k for k,v in checks.items() if not v]
        if diffs: failures.append(dict(run_id=record['run_id'],search_query_id=sq['search_query_id'],checks=diffs))
        pairs[group]+=len(selected.candidate_case_ids); hits[group]+=len(selected.hits); b0_pairs[group]+=len(baseline.candidate_case_ids)
        row=dict(cohort=group,run_id=record['run_id'],query_case=record['query_case'],
                 search_query_id=sq['search_query_id'],event_seq=sq['event_result_seq'],
                 b0_pairs=len(baseline.candidate_case_ids),selected_pairs=len(selected.candidate_case_ids),
                 b0_hits=len(baseline.hits),p1_hits=len(selected.hits),
                 selected_candidates='|'.join(selected.candidate_case_ids),
                 ordered_hit_refs='|'.join(h['hit_ref'] for h in selected.hits),
                 source_ranks='|'.join(str(h['rank']) for h in selected.hits),
                 selection_fingerprint=fingerprint(asdict(selected)),exact_match=not diffs,diff='|'.join(diffs) or 'NONE')
        rows.append(row)
        locked.append((group,record,sq,baseline,selected))
    # Persist before inspecting gold/verdicts or cost traces: this is an offline
    # output lock, not a campaign seal, pin, manifest, or operational permission.
    r21.write_csv(output_dir/'R22_SELECTIONS.csv',rows)
    lock_hash=sha256((output_dir/'R22_SELECTIONS.csv').read_bytes()).hexdigest()
    expected={'Production_complete':375,'E1_complete':160,'006926_partial_audit':87}
    if dict(pairs)!=expected or len(rows)!=86:
        failures.append(dict(pairs=dict(pairs),expected=expected,search_queries=len(rows)))
    if hits['Production_complete']!=410 or hits['E1_complete']!=166:
        failures.append(dict(unexpected_hits=dict(hits)))

    # Evaluator-only data; none of these fields enter shortlist APIs.
    trace_path=artifact_root/'pipeline_v2/reviews/cm4_passage_evidence_audit_20261216/RESULTS/historical_evidence_traces.json'
    traces={(r['run_id'],r['query_case']):r for r in r1.read_json(trace_path)}
    gold_paths,focus=[],[]
    qc=defaultdict(lambda:dict(gold=set(),b0=set(),selected=set(),b0_pairs=0,pairs=0,hits=0))
    missing_trace=0
    for group,record,sq,baseline,selected in locked:
        selected_cases=set(selected.candidate_case_ids)
        key=(group,record['run_id'],record['query_case'])
        q=qc[key];q['gold']=set(record['gold']);q['b0'].update(baseline.candidate_case_ids);q['selected'].update(selected_cases)
        q['b0_pairs']+=len(baseline.candidate_case_ids);q['pairs']+=len(selected_cases);q['hits']+=len(selected.hits)
        trace_sqs={s['search_query_id']:s for s in traces[(record['run_id'],record['query_case'])]['search_queries']}
        trace=trace_sqs[sq['search_query_id']]
        for candidate in baseline.candidate_case_ids:
            old=[h for h in baseline.hits if h['case_id']==candidate]
            new=[h for h in selected.hits if h['case_id']==candidate]
            historical=trace['pair_traces'].get(candidate,{})
            if not historical:missing_trace+=1
            edge=historical.get('citation_edge') or {}
            row=dict(cohort=group,run_id=record['run_id'],query_case=record['query_case'],
                     search_query_id=sq['search_query_id'],candidate_case=candidate,
                     retained=candidate in selected_cases,b0_refs='|'.join(h['hit_ref'] for h in old),
                     p1_refs='|'.join(h['hit_ref'] for h in new),
                     b0_hits_preserved=(old==new) if new else 'REMOVED_CANDIDATE',
                     historical_turn1_request_id=historical.get('turn1_request_id',''),
                     historical_turn1_b_spans=json.dumps(historical.get('turn1_b_spans',[]),separators=(',',':')),
                     historical_cited_refs='|'.join(edge.get('b_refs') or []),
                     counterfactual_bytes_seen_after_fit='UNKNOWN',counterfactual_cited_refs='UNKNOWN')
            if candidate in q['gold']:gold_paths.append(row)
            if record['query_case']=='024310.txt' and candidate in ('064454.txt','092108.txt'):focus.append(row)
    r21.write_csv(output_dir/'R22_GOLD_PATHS.csv',gold_paths)
    r21.write_csv(output_dir/'R22_FOCUS.csv',focus)
    per_query=[]
    for (group,run,query),q in qc.items():
        per_query.append(dict(cohort=group,run_id=run,query_case=query,b0_pairs=q['b0_pairs'],selected_pairs=q['pairs'],
                              p1_hits=q['hits'],gold_total=len(q['gold']),b0_gold=len(q['gold']&q['b0']),
                              selected_gold=len(q['gold']&q['selected']),
                              gold_gained='|'.join(sorted(q['gold']&q['selected']-q['b0'])),
                              gold_lost='|'.join(sorted(q['gold']&q['b0']-q['selected']))))
    r21.write_csv(output_dir/'R22_PER_QUERY_CASE.csv',per_query)
    summary=dict(checkpoint='R2.2',parent='8be3ccc14bd63b075152c6ee1d8598f87b8af54a',
                 search_queries=len(rows),b0_pairs=dict(b0_pairs),selected_pairs=dict(pairs),p1_hits=dict(hits),
                 max_hits_per_search_query=max(r['p1_hits'] for r in rows),failures=failures,
                 selection_csv_sha256=lock_hash,input_hashes=input_hashes,
                 trace_sha256=sha256(trace_path.read_bytes()).hexdigest(),missing_pair_traces=missing_trace,
                 wall_s=time.perf_counter()-wall,cpu_s=time.process_time()-cpu,
                 new_provider_requests=0,new_helper_requests=0,new_tokens=0,new_cost=0,
                 downstream_changed_fit='UNKNOWN; retained B0 hits are identical, no counterfactual downstream requests generated')
    (output_dir/'R22_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2))
    return bool(failures)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    raise SystemExit(run(args.artifact_root,args.output_dir))
