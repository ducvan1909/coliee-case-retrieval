"""Post-selection R2.3 evaluator. Never called by the selection policy."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint

POLICIES=('B0','B4a_P1','B4d_P1_historical','expand_one','expand_fill')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_csv(path,rows):
    if not rows:return
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def selections(record):
    if record['status']!='EVALUATED':return {}
    outputs={'B0':record['b0']['hits'],'B4a_P1':record['seed']['hits']}
    if record['historical_b4d']['status']=='AVAILABLE':
        outputs['B4d_P1_historical']=record['historical_b4d']['selected_passages']
    for variant,name in [('add_one','expand_one'),('fill_slots','expand_fill')]:
        value=record['variants'][variant]
        outputs[name]=value['seed']['hits']+value['new_hits']
    return outputs


def resolve_source(hit,artifact_root,cache):
    key=(hit['case_id'],hit['source_hash'])
    if key not in cache:
        path=artifact_root/'data/task1_train_files_2026/cases'/hit['case_id']
        try:
            raw=path.read_bytes()
            cache[key]=(raw,'RESOLVED' if sha256(raw).hexdigest()==hit['source_hash'] else 'HASH_MISMATCH')
        except OSError:cache[key]=(None,'UNKNOWN_SOURCE_UNAVAILABLE')
    raw,status=cache[key]
    if status!='RESOLVED':return status
    start,end=hit['span_bytes']
    try:
        if not 0<=start<end<=len(raw) or not raw[start:end].decode('utf-8').strip():return 'INVALID_SOURCE_SPAN'
    except UnicodeDecodeError:return 'INVALID_UTF8_SPAN'
    return 'RESOLVED_HASH_SPAN'


def run(artifact_root,results_dir,output_dir):
    started,cpu=time.perf_counter(),time.process_time()
    lock_path=results_dir/'R23_LOCK.json';selection_path=results_dir/'R23_SELECTIONS.json'
    lock=read_json(lock_path)
    assert sha256(selection_path.read_bytes()).hexdigest()==lock['selection_checksum']
    for path,expected in lock['input_and_code_checksums'].items():
        assert sha256(Path(path).read_bytes()).hexdigest()==expected, 'Frozen code/input changed: '+path
    payload=read_json(selection_path);assert fingerprint(payload['config'])==lock['config_checksum']
    records=payload['records']
    for record in records:
        assert record['selection_checksum']==fingerprint({k:v for k,v in record.items() if k!='selection_checksum'})
    # Gold, verdict and usage are first accessed here, after the output/code lock.
    audit=artifact_root/'pipeline_v2/reviews'
    inventory=read_json(audit/'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    inventory={(r['run_id'],r['query_case']):r for r in inventory}
    traces=read_json(audit/'cm4_passage_evidence_audit_20261216/RESULTS/historical_evidence_traces.json')
    traces={(r['run_id'],r['query_case']):{s['search_query_id']:s for s in r['search_queries']} for r in traces}
    with (ROOT/'pipeline_v2/reviews/cm4_quality_r2/R22_SELECTIONS.csv').open(encoding='utf-8') as stream:
        prior={(r['run_id'],r['query_case'],r['search_query_id']):r for r in csv.DictReader(stream)}
    with (ROOT/'pipeline_v2/reviews/cm4_quality_r2/R22_PAIR_COSTS.csv').open(encoding='utf-8') as stream:
        pair_costs=list(csv.DictReader(stream))
    with (ROOT/'pipeline_v2/reviews/cm4_quality_r2/R22_COST_BUCKETS.csv').open(encoding='utf-8') as stream:
        shared={r['cohort']:r for r in csv.DictReader(stream) if r['bucket']=='shared_navigation'}
    cost_index=defaultdict(list)
    for row in pair_costs:cost_index[(row['run_id'],row['query_case'],row['search_query_id'],row['candidate_case'])].append(row)
    qc={};gold_paths=[];evidence=[];headroom=[];new_hits=[];source_cache={};checks=[]
    costs=defaultdict(lambda:defaultdict(float))
    for record in records:
        group,run,query,sqid=(record[k] for k in ('cohort','run_id','query_case','search_query_id'))
        inv=inventory[(run,query)];gold=set(inv['gold']);tp=gold&set(inv['prediction'])
        for policy in POLICIES:
            qc.setdefault((group,run,query,policy),dict(gold=gold,tp=tp,candidates=set(),pairs=0,hits=0,queries=0,cap_exceeded=0,cite_paths=0,missing=0))
        if record['status']!='EVALUATED':
            for policy in POLICIES:qc[(group,run,query,policy)]['missing']+=1
            continue
        outputs=selections(record)
        seed=record['seed']['hits'];baseline=record['b0']['hits']
        b0_cases={h['case_id'] for h in baseline};seed_cases={h['case_id'] for h in seed}
        pool=record['pool_index'];pool_cases={h['case_id'] for h in pool}
        pool_by_ref={h['hit_ref']:h for h in pool}
        if 'B4d_P1_historical' in outputs:
            historical=record['historical_b4d']
            checks.append(list(dict.fromkeys(h['case_id'] for h in historical['selected_passages']))==historical['selected_candidates'])
            checks.append(all(h['hit_ref'] in pool_by_ref and all(h[k]==pool_by_ref[h['hit_ref']][k] for k in ('case_id','score','source_hash','case_rank','span_bytes')) and h['passage_rerank_rank']==pool_by_ref[h['hit_ref']]['source_rank'] for h in historical['selected_passages']))
        sq_inv=next(s for s in inv['search_queries'] if s['search_query_id']==sqid)
        source_trace=traces[(run,query)][sqid]
        previous=prior[(run,query,sqid)]
        checks.extend([list(record['seed']['candidate_case_ids'])==previous['selected_candidates'].split('|'),
                       [h['hit_ref'] for h in seed]==previous['ordered_hit_refs'].split('|')])
        for variant in ('add_one','fill_slots'):
            value=record['variants'][variant];fresh=value['new_hits'];ranks=value['new_hit_source_ranks']
            intact=value['seed']==record['seed']
            assert intact and len(seed)+len(fresh)<=10
            assert len(fresh)<=1 if variant=='add_one' else len(fresh)<=10-len(seed)
            assert not ({h['case_id'] for h in fresh}&b0_cases)
            assert len({h['case_id'] for h in fresh})==len(fresh)
            for hit,rank in zip(fresh,ranks):
                assert rank>=11 and pool[rank-1]['hit_ref']==hit['hit_ref']
                assert rank==min(p['source_rank'] for p in pool if p['case_id']==hit['case_id'])
                new_hits.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,
                                     variant=variant,candidate_case=hit['case_id'],hit_ref=hit['hit_ref'],
                                     source_rank=rank,score=hit['score'],source_hash=hit['source_hash'],
                                     span_bytes=json.dumps(hit['span_bytes']),
                                     source_resolve=resolve_source(hit,artifact_root,source_cache),
                                     read_authority='UNKNOWN_NOT_GRANTED',bytes_after_fit='UNKNOWN',verdict='UNKNOWN'))
            evidence.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,
                                 variant=variant,seed_hits=len(seed),new_hits=len(fresh),total_hits=len(seed)+len(fresh),
                                 free_slots=value['free_slots'],seed_exact_match=intact,
                                 seed_refs_sha256=fingerprint([h['hit_ref'] for h in seed]),
                                 new_refs='|'.join(h['hit_ref'] for h in fresh),
                                 new_source_ranks='|'.join(map(str,ranks)),status=value['status']))
        b4d_cases={h['case_id'] for h in outputs.get('B4d_P1_historical',[])}
        headroom.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,
                             seed_hits=len(seed),free_slots=10-len(seed),
                             add_one=len(record['variants']['add_one']['new_hits']),
                             fill_slots=len(record['variants']['fill_slots']['new_hits']),
                             b4d_hits=len(outputs.get('B4d_P1_historical',[])),
                             no_slot_b4d_gold_opportunities='|'.join(sorted((b4d_cases-b0_cases)&gold)) if len(seed)==10 else ''))
        for policy in POLICIES:
            q=qc[(group,run,query,policy)]
            if policy not in outputs:q['missing']+=1;continue
            selected=outputs[policy];cases={h['case_id'] for h in selected}
            q['candidates'].update(cases);q['pairs']+=len(cases);q['hits']+=len(selected);q['queries']+=1;q['cap_exceeded']+=int(len(selected)>10)
            q['cite_paths']+=sum(c in cases and c in tp and (p.get('citation_edge') or {}).get('citation_relation')=='cites_B' for c,p in source_trace['pair_traces'].items())
            ctot=costs[(group,policy)]
            ctot['new_pairs_unknown_cost']+=len(cases-b0_cases)
            for candidate in b0_cases:
                suffix='kept' if candidate in cases else 'dropped'
                for row in cost_index[(run,query,sqid,candidate)]:
                    kind='review' if row['bucket'].startswith('pair_review_') else 'open_navigation'
                    ctot[kind+'_'+suffix+'_known_usd']+=float(row['known_cost_usd'])
                    for metric in ('logical_requests','physical_attempts','retry_attempts','repair_requests','unknown_cost_attempts','input_tokens_known','output_tokens_known'):
                        ctot[suffix+'_'+metric]+=float(row[metric])
            for candidate in sorted(gold):
                relevant=[h for h in pool if h['case_id']==candidate]
                best=relevant[0] if relevant else None
                selected_refs=[h['hit_ref'] for h in selected if h['case_id']==candidate]
                if candidate in cases:reason='SELECTED'
                elif candidate in b0_cases:reason='REMOVED_WITHIN_TOP10'
                elif not relevant:
                    reason='POOL_MISSING_PASSAGE' if candidate in sq_inv['rerank_pool'] else 'OUTSIDE_SCORED_CASE_POOL'
                elif policy in ('expand_one','expand_fill') and len(seed)==10:reason='NO_FREE_SLOTS'
                elif policy=='expand_one':reason='ONE_CANDIDATE_LIMIT'
                elif policy=='expand_fill':reason='SLOTS_USED_BY_EARLIER_CANDIDATES'
                else:reason='NOT_SELECTED_BY_POLICY'
                gold_paths.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,
                                       policy=policy,gold_candidate_case=candidate,in_scored_pool=bool(relevant),
                                       in_fused_case_union=candidate in sq_inv['case_union'],in_rerank_case_pool=candidate in sq_inv['rerank_pool'],in_b0=candidate in b0_cases,in_seed=candidate in seed_cases,selected=candidate in cases,
                                       best_source_rank=best['source_rank'] if best else '',best_hit_ref=best['hit_ref'] if best else '',
                                       best_score=best['score'] if best else '',free_slots=10-len(seed),
                                       selected_refs='|'.join(selected_refs),reason=reason,
                                       historical_tp=candidate in tp,counterfactual_verdict='UNKNOWN'))
    assert len(records)==86
    baseline_checks=all(checks) and not lock['statuses']['MISMATCH']
    per_query=[];gold_summary=[]
    for (group,run,query,policy),q in qc.items():
        base=qc[(group,run,query,'B0')];seed=qc[(group,run,query,'B4a_P1')]
        per_query.append(dict(cohort=group,run_id=run,query_case=query,policy=policy,
                              evaluated_search_queries=q['queries'],unknown_search_queries=q['missing'],pairs=q['pairs'],hits=q['hits'],
                              unique_candidate_cases=len(q['candidates']),gold_total=len(q['gold']),gold_selected=len(q['gold']&q['candidates']),
                              gold_gained_vs_b0='|'.join(sorted(q['gold']&q['candidates']-base['candidates'])),
                              gold_lost_vs_b0='|'.join(sorted(q['gold']&base['candidates']-q['candidates'])),
                              historical_tp_total=len(q['tp']),historical_tp_accessible=len(q['tp']&q['candidates']),historical_tp_cite_paths=q['cite_paths'],cap_exceeded=q['cap_exceeded']))
        for candidate in sorted(q['gold']):
            paths=[r for r in gold_paths if r['run_id']==run and r['query_case']==query and r['policy']==policy and r['gold_candidate_case']==candidate]
            gold_summary.append(dict(cohort=group,run_id=run,query_case=query,policy=policy,gold_candidate_case=candidate,
                                     b0_accessible=candidate in base['candidates'],seed_accessible=candidate in seed['candidates'],
                                     selected=candidate in q['candidates'],new_unique_vs_b0=candidate not in base['candidates'] and candidate in q['candidates'],
                                     lost_vs_b0=candidate in base['candidates'] and candidate not in q['candidates'],
                                     selected_search_query_ids='|'.join(r['search_query_id'] for r in paths if r['selected']),
                                     not_selected_reasons=json.dumps(dict(Counter(r['reason'] for r in paths if not r['selected'])),sort_keys=True)))
    comparison=[];cost_rows=[]
    for group in dict.fromkeys(r['cohort'] for r in records):
        for policy in POLICIES:
            rows=[r for r in per_query if r['cohort']==group and r['policy']==policy]
            comparison.append(dict(cohort=group,policy=policy,query_cases=len(rows),expected_search_queries=sum(r['cohort']==group for r in records),
                                   evaluated_search_queries=sum(r['evaluated_search_queries'] for r in rows),unknown_search_queries=sum(r['unknown_search_queries'] for r in rows),
                                   pairs=sum(r['pairs'] for r in rows),hits=sum(r['hits'] for r in rows),
                                   unique_candidate_cases_by_query_case=sum(r['unique_candidate_cases'] for r in rows),
                                   gold_total=sum(r['gold_total'] for r in rows),gold_selected=sum(r['gold_selected'] for r in rows),
                                   gold_gained_vs_b0=sum(len(r['gold_gained_vs_b0'].split('|')) for r in rows if r['gold_gained_vs_b0']),gold_lost_vs_b0=sum(len(r['gold_lost_vs_b0'].split('|')) for r in rows if r['gold_lost_vs_b0']),
                                   historical_tp_total=sum(r['historical_tp_total'] for r in rows),historical_tp_accessible=sum(r['historical_tp_accessible'] for r in rows),
                                   cap_exceeded_search_queries=sum(r['cap_exceeded'] for r in rows)))
            values=costs[(group,policy)]
            cost_rows.append(dict(cohort=group,policy=policy,**{k:values[k] for k in sorted({key for v in costs.values() for key in v})},
                                  shared_navigation_known_usd=float(shared[group]['known_cost_usd']),
                                  new_pair_dollars='UNKNOWN',counterfactual_total_cost='UNKNOWN'))
    expected={'Production_complete':(473,375,410),'E1_complete':(203,160,166),'006926_partial_audit':(124,87,99)}
    for group,(base_pairs,seed_pairs,seed_hits) in expected.items():
        b=next(r for r in comparison if r['cohort']==group and r['policy']=='B0');s=next(r for r in comparison if r['cohort']==group and r['policy']=='B4a_P1')
        baseline_checks &= b['pairs']==base_pairs and s['pairs']==seed_pairs and s['hits']==seed_hits
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,rows in [('POLICY_COMPARISON.csv',comparison),('PER_QUERY_CASE.csv',per_query),('GOLD_PATHS.csv',gold_paths),('GOLD_SUMMARY.csv',gold_summary),('EVIDENCE_DIFF.csv',evidence),('HEADROOM.csv',headroom),('NEW_HITS.csv',new_hits),('HISTORICAL_COST_PARTITION.csv',cost_rows)]:write_csv(output_dir/name,rows)
    gates={}
    for policy in ('expand_one','expand_fill'):
        complete=[r for r in per_query if r['policy']==policy and r['cohort'] in ('Production_complete','E1_complete')]
        gain={g:sum(len(r['gold_gained_vs_b0'].split('|')) for r in complete if r['cohort']==g and r['gold_gained_vs_b0']) for g in ('Production_complete','E1_complete')}
        loss={g:sum(len(r['gold_lost_vs_b0'].split('|')) for r in complete if r['cohort']==g and r['gold_lost_vs_b0']) for g in ('Production_complete','E1_complete')}
        gates[policy]=dict(no_unknown=not any(r['unknown_search_queries'] for r in complete),gold_gained_by_cohort=gain,gold_lost_by_cohort=loss,
                           no_cap_violation=not any(r['cap_exceeded'] for r in complete),
                           eligible_to_propose_further_experiment=bool(baseline_checks and not any(loss.values()) and any(gain.values()) and not any(r['unknown_search_queries'] or r['cap_exceeded'] for r in complete)))
    summary=dict(baseline_checks_pass=bool(baseline_checks),records=len(records),statuses=lock['statuses'],
                 selection_checksum=lock['selection_checksum'],config_checksum=lock['config_checksum'],
                 evidence_preserved=all(r['seed_exact_match'] for r in evidence),
                 source_resolve=dict(Counter(r['source_resolve'] for r in new_hits)),gates=gates,
                 wall_s=time.perf_counter()-started,cpu_s=time.process_time()-cpu,new_requests=0,new_tokens=0,new_cost=0,
                 limitation='Historical exploratory membership only; new-hit authority, fitted bytes, verdict and incremental dollars UNKNOWN')
    (output_dir/'EVALUATION_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    (output_dir/'SELECTION_LOCK.json').write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2));print(json.dumps(comparison,indent=2))
    return not baseline_checks


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--results-dir',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    args=parser.parse_args();raise SystemExit(run(args.artifact_root,args.results_dir,args.output_dir))
