"""Read-only retrieval/Review flow audit of the frozen 86-search-query scope."""
import argparse,csv,json,sqlite3,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1


def run(artifact_root,output_dir):
    started,cpu=time.perf_counter(),time.process_time();rows=[];cases=[]
    inventory=r1.read_json(artifact_root/'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    for record in inventory:
        group=r1.cohort(record)
        if group is None:continue
        db=Path(record['case_dir'])/'work/native/session/events.sqlite3'
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as connection:
            events=connection.execute("SELECT seq,json_extract(record,'$.kind'),json_extract(record,'$.action_id'),json_extract(record,'$.request_id'),json_extract(record,'$.action.action'),json_extract(record,'$.status'),json_extract(record,'$.cm_search_query_id'),json_extract(record,'$.cm_context.mode') FROM events WHERE json_extract(record,'$.kind') IN ('action_started','action_result','request_admitted') ORDER BY seq").fetchall()
        starts={aid:(seq,rid,name) for seq,kind,aid,rid,name,*_ in events if kind=='action_started'}
        sqs=record['search_queries'];scope_ids={s['search_query_id'] for s in sqs}
        reviews=[e for e in events if e[1]=='request_admitted' and e[6] in scope_ids and e[7] in ('results','assessment','identity_check')]
        first_review=min((e[0] for e in reviews),default=None)
        pair_actions=[(seq,name,aid,rid) for seq,kind,aid,rid,name,*_ in events if kind=='action_started' and name in ('open_candidate_passages','conclude_candidate','conclude_search_query')]
        interleaved=0
        for index,sq in enumerate(sqs):
            sqid=sq['search_query_id'];result_seq=sq['event_result_seq'];start_seq,rid,_=starts[sqid]
            nxt=starts[sqs[index+1]['search_query_id']][0] if index+1<len(sqs) else None
            rqs=[e for e in reviews if e[6]==sqid]
            first=min((e[0] for e in rqs),default=None)
            before_next=bool(nxt and first and first<nxt)
            interleaved+=before_next
            rows.append(dict(cohort=group,run_id=record['run_id'],query_case=record['query_case'],search_query_id=sqid,search_request_id=rid,search_started_seq=start_seq,scored_hits_available_seq=result_seq,first_review_request_seq=first or '',first_review_request_id=min(rqs,key=lambda e:e[0])[3] if rqs else '',next_search_started_seq=nxt or '',review_before_next_search=before_next,review_requests_before_next_search=sum(result_seq<e[0] and (nxt is None or e[0]<nxt) for e in rqs),b0_hit_budget=len(sq['runtime_hits'])))
        cases.append(dict(cohort=group,run_id=record['run_id'],query_case=record['query_case'],search_queries=len(sqs),first_review_seq=first_review,searches_started_before_first_review=sum(starts[s['search_query_id']][0]<first_review for s in sqs) if first_review else 0,all_scored_before_first_review=bool(first_review and max(s['event_result_seq'] for s in sqs)<first_review),review_between_searches=interleaved,adjacent_search_pairs=max(0,len(sqs)-1),b0_budget=sum(len(s['runtime_hits']) for s in sqs)))
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('FLOW_TRACE.csv',rows),('FLOW_CASES.csv',cases)]:
        with (output_dir/name).open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(data[0]));writer.writeheader();writer.writerows(data)
    summary=dict(cases=cases,search_queries=len(rows),wall_s=time.perf_counter()-started,cpu_s=time.process_time()-cpu,new_requests=0,new_tokens=0,new_cost=0)
    (output_dir/'FLOW_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--artifact-root',type=Path,required=True);parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    args=parser.parse_args();run(args.artifact_root,args.output_dir)
