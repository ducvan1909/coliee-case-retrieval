"""Attribute historical controller attempts after frozen R2.2 selection.

All reported costs are paid historical costs, never live savings. Pair Review,
pair-specific open navigation, shared navigation, and unallocated scope remain
separate; failed/retry/unknown attempts are included once. No provider calls.
"""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.reviews.cm4_quality_r2 import replay_evidence as r21


def read_json(path):
    if os.name=='nt' and len(str(path))>=240 and not str(path).startswith('\\\\?\\'):
        path=Path('\\\\?\\'+os.path.abspath(path))
    return json.loads(path.read_text(encoding='utf-8'))


def metrics():
    return dict(logical_requests=0,physical_attempts=0,retry_attempts=0,failed_http_attempts=0,
                failed_request_results=0,repair_requests=0,unknown_cost_attempts=0,
                unknown_input_attempts=0,unknown_output_attempts=0,admitted_without_attempt=0,
                unknown_request_results=0,known_cost_usd=0.0,input_tokens_known=0,
                output_tokens_known=0,transport_ms_sum=0.0)


def add(target,source):
    for key,value in source.items():target[key]+=value


def audit(artifact_root,output_dir):
    wall,cpu=time.perf_counter(),time.process_time()
    lock=output_dir/'R22_SELECTIONS.csv'
    lock_hash=sha256(lock.read_bytes()).hexdigest()
    with lock.open(encoding='utf-8') as stream: selections=list(csv.DictReader(stream))
    selected={(r['run_id'],r['query_case'],r['search_query_id']):set(filter(None,r['selected_candidates'].split('|'))) for r in selections}
    audit_root=artifact_root/'pipeline_v2/reviews'
    inventory=r1.read_json(audit_root/'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    trace_path=audit_root/'cm4_passage_evidence_audit_20261216/RESULTS/historical_evidence_traces.json'
    traces={(r['run_id'],r['query_case']):r for r in r1.read_json(trace_path)}
    summaries=defaultdict(metrics);pair_rows=[];seen=set();scope=[];missing=[]
    for record in inventory:
        group=r1.cohort(record)
        if group is None:continue
        run,query=record['run_id'],record['query_case']
        trace=traces[(run,query)]
        sqs={s['search_query_id']:s for s in trace['search_queries']}
        sqs={k:v for k,v in sqs.items() if (run,query,k) in selected}
        frozen_rids=set()
        for sq in sqs.values():
            for pair in sq['pair_traces'].values():
                frozen_rids.update(pair.get('open_request_ids',[]))
                frozen_rids.update(t['request_id'] for t in pair.get('turns_compact',[]))
        case_dir=Path(record['case_dir']);db=case_dir/'work/native/session/events.sqlite3'
        # Project in SQLite instead of decoding or saving full cm_context blobs.
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as connection:
            events=connection.execute(
                "SELECT seq,json_extract(record,'$.kind'),json_extract(record,'$.request_id'),"
                "json_extract(record,'$.cm_search_query_id'),json_extract(record,'$.cm_context.mode'),"
                "json_extract(record,'$.cm_context.candidate_id'),json_extract(record,'$.status'),"
                "json_extract(record,'$.cm_tool_repair'),json_extract(record,'$.action.action') "
                "FROM events WHERE json_extract(record,'$.kind') IN "
                "('request_admitted','request_result','request_reconciled','action_started','action_result') ORDER BY seq").fetchall()
        known_seqs=[e[0] for e in events if e[2] in frozen_rids]
        cutoff=max(e[0] for e in events) if record['workflow_complete'] else max(known_seqs)
        admissions={};results={};actions={}
        for seq,kind,rid,sqid,mode,candidate,status,repair,action in events:
            if seq>cutoff:continue
            if kind=='request_admitted' and sqid in sqs:
                admissions[rid]=(seq,sqid,mode,candidate)
            elif kind in ('request_result','request_reconciled'):
                results[rid]=(status,bool(repair))
                if action:actions[rid]=action
            elif kind=='action_started' and action:actions[rid]=action
        scope.append(dict(run_id=run,query_case=query,scope_event_seq=cutoff,requests=len(admissions),
                          scope_rule='full completed case' if record['workflow_complete'] else 'through last frozen trace request event; later operations excluded'))
        directories=defaultdict(list)
        request_root=case_dir/'work/native/openrouter_requests'
        for directory in request_root.iterdir():
            if directory.is_dir():directories[directory.name.split('-retry',1)[0]].append(directory)
        pair_metrics=defaultdict(metrics);pair_ids=defaultdict(list)
        for rid,(seq,sqid,mode,candidate) in admissions.items():
            identity=(run,query,rid)
            if identity in seen:raise ValueError('Duplicate historical request attribution '+rid)
            seen.add(identity)
            retained_cases=selected[(run,query,sqid)]
            pair_case=candidate if mode in ('assessment','identity_check') else None
            if mode=='results' and actions.get(rid)=='open_candidate_passages':
                matches=[case for case,pair in sqs[sqid]['pair_traces'].items() if rid in pair.get('open_request_ids',[])]
                if len(matches)==1:pair_case=matches[0]
            if pair_case in sqs[sqid]['runtime_shortlist_candidates']:
                kept=pair_case in retained_cases
                bucket=('pair_review_' if mode in ('assessment','identity_check') else 'pair_open_navigation_')+('kept' if kept else 'dropped')
            elif mode=='results' and actions.get(rid)!='open_candidate_passages':
                bucket='shared_navigation';pair_case=None
            else:bucket='unallocated';pair_case=None
            m=metrics();m['logical_requests']=1
            status,repair=results.get(rid,(None,False))
            m['repair_requests']=int(repair)
            m['failed_request_results']=int(status not in (None,'success','reconciled'))
            m['unknown_request_results']=int(status is None)
            attempts=sorted(directories.get(rid,[]),key=lambda p:(p.name!=rid,p.name))
            m['physical_attempts']=len(attempts);m['retry_attempts']=max(0,len(attempts)-1)
            if not attempts:m['admitted_without_attempt']=1;missing.append(dict(run_id=run,query_case=query,request_id=rid,reason='No physical attempt directory'))
            for directory in attempts:
                response=read_json(directory/'response.json') if (directory/'response.json').is_file() else {}
                try:body=json.loads(response.get('body') or '{}')
                except (ValueError,TypeError):body={}
                usage=body.get('usage') if isinstance(body,dict) and isinstance(body.get('usage'),dict) else {}
                code=response.get('status_code')
                m['failed_http_attempts']+=int(type(code) is int and not 200<=code<300)
                m['transport_ms_sum']+=response.get('http_elapsed_ms') or 0
                for field,out,unknown in [('cost','known_cost_usd','unknown_cost_attempts'),('prompt_tokens','input_tokens_known','unknown_input_attempts'),('completion_tokens','output_tokens_known','unknown_output_attempts')]:
                    value=usage.get(field)
                    if type(value) in (float,int):m[out]+=value
                    else:m[unknown]+=1
            add(summaries[(group,bucket)],m)
            if pair_case is not None:
                add(pair_metrics[(sqid,pair_case,bucket)],m);pair_ids[(sqid,pair_case,bucket)].append(rid)
        for sqid,sq in sqs.items():
            for case,pair in sq['pair_traces'].items():
                for part in ('pair_review_','pair_open_navigation_'):
                    bucket=part+('kept' if case in selected[(run,query,sqid)] else 'dropped')
                    values=pair_metrics[(sqid,case,bucket)]
                    pair_rows.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,
                                          candidate_case=case,bucket=bucket,request_ids='|'.join(pair_ids[(sqid,case,bucket)]),
                                          **values,ag_review_cost_usd=pair['totals']['cost_usd'] if part=='pair_review_' else 'NOT_APPLICABLE'))
    r21.write_csv(output_dir/'R22_PAIR_COSTS.csv',pair_rows)
    aggregate=[dict(cohort=group,bucket=bucket,**values) for (group,bucket),values in summaries.items()]
    r21.write_csv(output_dir/'R22_COST_BUCKETS.csv',aggregate)
    summary=dict(selection_sha256=lock_hash,trace_sha256=sha256(trace_path.read_bytes()).hexdigest(),
                 historical_scoped_requests=len(seen),scope=scope,missing_attempt_artifacts=missing,
                 wall_s=time.perf_counter()-wall,cpu_s=time.process_time()-cpu,
                 transport_ms_is_sum_not_wall_time=True,new_provider_calls=0,new_helper_calls=0,
                 new_cost_usd=0,modal_usd='UNKNOWN',
                 interpretation='Historical paid usage partition; changed downstream fitting/navigation/verdict/cost are UNKNOWN; no live savings claim')
    (output_dir/'R22_COST_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(historical_requests=len(seen),buckets=aggregate,missing_attempt_artifacts=len(missing),wall_s=summary['wall_s'],cpu_s=summary['cpu_s']),indent=2))


def verify_partition(output_dir):
    with (output_dir/'R22_COST_BUCKETS.csv').open(encoding='utf-8') as stream:
        buckets=list(csv.DictReader(stream))
    with (output_dir/'R22_PAIR_COSTS.csv').open(encoding='utf-8') as stream:
        pairs=list(csv.DictReader(stream))
    summary=read_json(output_dir/'R22_COST_SUMMARY.json')
    assert summary['selection_sha256']==sha256((output_dir/'R22_SELECTIONS.csv').read_bytes()).hexdigest()
    ids=[(r['run_id'],r['query_case'],rid) for r in pairs for rid in r['request_ids'].split('|') if rid]
    assert len(ids)==len(set(ids)), 'Historical pair request attributed twice'
    assert sum(int(r['logical_requests']) for r in buckets)==summary['historical_scoped_requests']
    max_delta=max(abs(float(r['known_cost_usd'])-float(r['ag_review_cost_usd'])) for r in pairs if r['bucket'].startswith('pair_review_'))
    assert max_delta<1e-7, 'Review cost differs beyond AG per-pair rounding'
    cohorts={}
    for cohort in dict.fromkeys(r['cohort'] for r in buckets):
        rows=[r for r in buckets if r['cohort']==cohort]
        cost={r['bucket']:float(r['known_cost_usd']) for r in rows}
        cohorts[cohort]={k:sum(float(r[k]) for r in rows) for k in [
            'logical_requests','physical_attempts','retry_attempts','failed_http_attempts',
            'failed_request_results','repair_requests','unknown_cost_attempts',
            'input_tokens_known','output_tokens_known','transport_ms_sum']}
        cohorts[cohort]['buckets_known_usd']=cost
        cohorts[cohort]['total_known_usd']=sum(cost.values())
    result=dict(checks='PASS',pair_request_ids_unique=len(ids),
                max_pair_review_delta_vs_rounded_ag_usd=max_delta,cohorts=cohorts,
                selection_sha256=summary['selection_sha256'])
    (output_dir/'R22_COST_CHECKS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print('Cost partition verification PASS; unique pair request IDs:',len(ids))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    parser.add_argument('--verify-only',action='store_true',help='Verify existing cost partition without reading raw artifacts again')
    args=parser.parse_args()
    if not args.verify_only:audit(args.artifact_root,args.output_dir)
    verify_partition(args.output_dir)
