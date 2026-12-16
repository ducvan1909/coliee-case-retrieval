"""R2.4 post-lock evaluator; labels and historical costs never enter policy."""
import argparse,csv,json,sys,time
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_3.evaluate import read_json,write_csv,resolve_source
BASELINES=('B0','B4a_P1','R23_one','R23_fill','B4d_P1_historical')
BUDGET_POLICIES=tuple(mode+'_'+v for mode in ('sequential','foresight') for v in ('r24a','r24b','r24c'))
POLICIES=BASELINES+BUDGET_POLICIES+('tradeoff_separate',)


def views(record):
    if record['status']!='EVALUATED':return {}
    out={'B0':record['b0']['hits'],'B4a_P1':record['seed']['hits']}
    for variant,name in [('add_one','R23_one'),('fill_slots','R23_fill')]:
        x=record['variants'][variant];out[name]=x['seed']['hits']+x['new_hits']
    if record['historical_b4d']['status']=='AVAILABLE':out['B4d_P1_historical']=record['historical_b4d']['selected_passages']
    if record['budget_modes'].get('status')!='UNKNOWN':
        for mode in ('sequential','foresight'):
            for variant,value in record['budget_modes'][mode].items():out[mode+'_'+variant]=value['selected_hits']
    t=record['tradeoff']
    if t['status']!='UNKNOWN':out['tradeoff_separate']=t['retained_hits']+[h for g in t['added_groups'] for h in g['hits']]
    return out


def group_check(record,group):
    copy={k:v for k,v in group.items() if k!='binding'}
    assert group['binding']==fingerprint({'scope':record['scope'],'pool_binding':record['pool_binding'],'group':copy})
    hits=group['hits'];case=group['candidate_case'];pool=record['pool_index']
    assert group['cost']==len(hits)>0 and len(group['source_ranks'])==len(hits) and all(h['case_id']==case for h in hits)
    assert all(pool[rank-1]['hit_ref']==h['hit_ref'] for h,rank in zip(hits,group['source_ranks']))
    if group['kind']=='RESTORED_B0':assert hits==[h for h in record['b0']['hits'] if h['case_id']==case]
    else:
        assert group['kind']=='NEW_CANDIDATE' and group['cost']==1 and case not in record['b0']['candidate_case_ids']
        assert group['source_ranks'][0]==min(h['source_rank'] for h in pool if h['case_id']==case)


def run(artifact_root,results_dir,output_dir):
    wall,cpu=time.perf_counter(),time.process_time();lock=read_json(results_dir/'R24_LOCK.json')
    payload_path=results_dir/'R24_SELECTIONS.json'
    assert sha256(payload_path.read_bytes()).hexdigest()==lock['selection_checksum']
    for path,digest in lock['input_and_code_checksums'].items():assert sha256(Path(path).read_bytes()).hexdigest()==digest
    payload=read_json(payload_path);assert fingerprint(payload['config'])==lock['config_checksum']
    records=payload['records'];assert len(records)==86
    for r in records:assert r['selection_checksum']==fingerprint({k:v for k,v in r.items() if k!='selection_checksum'})
    # Evaluate prefix budgets in chronological order even if JSON containers are reordered.
    case_order={key:index for index,key in enumerate(dict.fromkeys((r['run_id'],r['query_case']) for r in records))}
    records=sorted(records,key=lambda r:(case_order[r['run_id'],r['query_case']],r['event_seq']))
    for key in case_order:
        items=[r for r in records if (r['run_id'],r['query_case'])==key]
        assert len({r['search_query_id'] for r in items})==len(items)
        assert all(a['event_seq']<b['event_seq'] for a,b in zip(items,items[1:]))
    previous=read_json(ROOT/'pipeline_v2/reviews/cm4_quality_r2_3/SELECTION_LOCK.json')
    comparator_exact=lock['comparator_selection_checksum']==previous['selection_checksum']
    # Evaluator-only label/verdict/usage reads begin AFTER all checks above.
    audit=artifact_root/'pipeline_v2/reviews'
    inventory={(r['run_id'],r['query_case']):r for r in read_json(audit/'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')}
    trace={(r['run_id'],r['query_case']):{s['search_query_id']:s for s in r['search_queries']} for r in read_json(audit/'cm4_passage_evidence_audit_20261216/RESULTS/historical_evidence_traces.json')}
    with (ROOT/'pipeline_v2/reviews/cm4_quality_r2/R22_PAIR_COSTS.csv').open(encoding='utf-8') as stream:cost_input=list(csv.DictReader(stream))
    with (ROOT/'pipeline_v2/reviews/cm4_quality_r2/R22_COST_BUCKETS.csv').open(encoding='utf-8') as stream:shared={r['cohort']:r for r in csv.DictReader(stream) if r['bucket']=='shared_navigation'}
    cost_idx=defaultdict(list)
    for r in cost_input:cost_idx[r['run_id'],r['query_case'],r['search_query_id'],r['candidate_case']].append(r)
    qc={};gold_paths=[];evidence=[];budget_trace=[];removed=[];added=[];cache={};costs=defaultdict(lambda:defaultdict(float));prefix=defaultdict(lambda:[0,0]);conservation=True
    for r in records:
        group,run,query,sqid=(r[k] for k in ('cohort','run_id','query_case','search_query_id'))
        inv=inventory[run,query];gold=set(inv['gold']);tp=gold&set(inv['prediction']);outputs=views(r)
        sq_inv=next(s for s in inv['search_queries'] if s['search_query_id']==sqid)
        reference_b0_hits=len(sq_inv['runtime_hits'])
        for policy in POLICIES:
            qc.setdefault((group,run,query,policy),dict(gold=gold,tp=tp,cases=set(),pairs=0,hits=0,queries=0,missing=0,over10=0,budget=0,seed_preserved=True,tp_paths=0,all_full=True))
        if r['status']=='EVALUATED':
            seed=r['seed']['hits'];b0=r['b0']['hits'];pool=r['pool_index'];b0_cases=set(r['b0']['candidate_case_ids'])
            assert len(b0)==reference_b0_hits
            sq_inv=next(s for s in inv['search_queries'] if s['search_query_id']==sqid)
            source_trace=trace[run,query][sqid]
        for policy in POLICIES:
            q=qc[group,run,query,policy]
            q['budget']+=reference_b0_hits  # evaluator denominator only; never credits policy
            q['all_full'] &= r.get('status')=='EVALUATED' and len(r['seed']['hits'])==len(r['b0']['hits'])==10
            if policy not in outputs:q['missing']+=1;continue
            selected=outputs[policy];cases={h['case_id'] for h in selected};refs={h['hit_ref'] for h in selected}
            q['seed_preserved'] &= {h['hit_ref'] for h in seed} <= refs
            q['cases'].update(cases);q['pairs']+=len(cases);q['hits']+=len(selected);q['queries']+=1;q['over10']+=int(len(selected)>10)
            q['tp_paths']+=sum(c in cases and c in tp and (p.get('citation_edge') or {}).get('citation_relation')=='cites_B' for c,p in source_trace['pair_traces'].items())
            groups=[];lost=[]
            if policy in BUDGET_POLICIES:
                mode,variant=policy.split('_',1);value=r['budget_modes'][mode][variant];groups=value['added_groups']
                assert value['seed']==r['seed'] and selected==seed+[h for g in groups for h in g['hits']]
                assert len(selected)<=20 and len({g['candidate_case'] for g in groups})==len(groups)
                assert not ({g['candidate_case'] for g in groups}&set(r['seed']['candidate_case_ids']))
                for g in groups:group_check(r,g)
                trace_value=value['trace']
                pref=prefix[run,query,policy];pref[0]+=len(b0);pref[1]+=len(selected)
                if mode=='sequential':assert pref[1]<=pref[0] and trace_value['cumulative_b0']==pref[0] and trace_value['cumulative_spent']==pref[1]
                budget_trace.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,event_seq=r['event_seq'],policy=policy,
                    b0_credit=len(b0),seed_hits=len(seed),added_hits=sum(g['cost'] for g in groups),selected_hits=len(selected),
                    restored_groups=sum(g['kind']=='RESTORED_B0' for g in groups),new_groups=sum(g['kind']=='NEW_CANDIDATE' for g in groups),
                    prefix_b0=pref[0],prefix_spent=pref[1],prefix_within_budget=pref[1]<=pref[0],
                    bank_before=trace_value.get('bank_before','NOT_APPLICABLE'),bank_after=trace_value.get('bank_after','NOT_APPLICABLE'),quota=trace_value.get('quota','GLOBAL_ALLOCATION'),
                    demand=trace_value['demand'],concentration=trace_value['concentration'],weight=trace_value['weight'],
                    checkpoint_binding=trace_value.get('checkpoint_binding','FORESIGHT_ONLY'),status=value['status']))
                intact=True
            elif policy=='tradeoff_separate':
                t=r['tradeoff'];groups=t.get('added_groups',[]);lost=t.get('removed_hits',[])
                assert not t['eligible_positive_gate']
                if lost:
                    oldcase=lost[0]['case_id'];assert lost==[h for h in seed if h['case_id']==oldcase]
                    assert t['retained_hits']==[h for h in seed if h['case_id']!=oldcase]
                for g in groups:group_check(r,g)
                intact=not lost;q['seed_preserved'] &= intact
                assert len(selected)<=len(b0)
                for hit in lost:removed.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,candidate_case=hit['case_id'],hit_ref=hit['hit_ref'],source_rank=hit['rank'],span_bytes=json.dumps(hit['span_bytes']),is_gold=hit['case_id'] in gold,historical_tp=hit['case_id'] in tp,all_queries_saturated='SEE_PER_QUERY_CASE'))
            else:intact=True
            if policy in BUDGET_POLICIES or policy=='tradeoff_separate':
                evidence.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,policy=policy,seed_hits=len(seed),seed_exact_preserved=intact,selected_hits=len(selected),
                    lost_seed_refs='|'.join(h['hit_ref'] for h in lost),added_refs='|'.join(h['hit_ref'] for g in groups for h in g['hits']),
                    lost_b0_refs='|'.join(h['hit_ref'] for h in b0 if h['hit_ref'] not in refs),measurement='SEPARATE_TRADEOFF' if policy=='tradeoff_separate' else 'SEED_PRESERVING'))
                for g in groups:
                    for hit,rank in zip(g['hits'],g['source_ranks']):added.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,policy=policy,kind=g['kind'],candidate_case=g['candidate_case'],hit_ref=hit['hit_ref'],source_rank=rank,score=hit['score'],source_resolve=resolve_source(hit,artifact_root,cache),read_permission=g['read_permission'],current_request_read_authority='UNKNOWN_NOT_GRANTED',group_binding=g['binding'],bytes_after_fit='UNKNOWN',verdict='UNKNOWN'))
            c=costs[group,policy];c['new_pairs_unknown_cost']+=len(cases-b0_cases)
            for candidate in b0_cases:
                suffix='kept' if candidate in cases else 'dropped'
                for cr in cost_idx[run,query,sqid,candidate]:
                    kind='review' if cr['bucket'].startswith('pair_review_') else 'open_navigation'
                    c[kind+'_'+suffix+'_known_usd']+=float(cr['known_cost_usd'])
                    for key in ('logical_requests','physical_attempts','retry_attempts','repair_requests','unknown_cost_attempts','input_tokens_known','output_tokens_known'):c[suffix+'_'+key]+=float(cr[key])
            for candidate in sorted(gold):
                eligible=[p for p in pool if p['case_id']==candidate];best=eligible[0] if eligible else None
                old=[h['hit_ref'] for h in b0 if h['case_id']==candidate];seed_refs=[h['hit_ref'] for h in seed if h['case_id']==candidate];sel=[h['hit_ref'] for h in selected if h['case_id']==candidate]
                reason='SELECTED' if sel else ('OUTSIDE_SCORED_CASE_POOL' if not eligible else ('TOP10_GROUP_NOT_RESTORED' if old else 'NOT_ALLOCATED_BY_POLICY'))
                gold_paths.append(dict(cohort=group,run_id=run,query_case=query,search_query_id=sqid,policy=policy,gold_candidate_case=candidate,
                    in_scored_pool=bool(eligible),in_rerank_pool=candidate in sq_inv['rerank_pool'],best_source_rank=best['source_rank'] if best else '',best_score=best['score'] if best else '',
                    b0_refs='|'.join(old),seed_refs='|'.join(seed_refs),selected_refs='|'.join(sel),selected=bool(sel),
                    lost_b0_refs='|'.join(ref for ref in old if ref not in refs),lost_seed_refs='|'.join(ref for ref in seed_refs if ref not in refs),reason=reason,historical_tp=candidate in tp,verdict='UNKNOWN'))
    per_query=[];gold_summary=[]
    for (group,run,query,policy),q in qc.items():
        b=qc[group,run,query,'B0'];s=qc[group,run,query,'B4a_P1']
        if policy in BUDGET_POLICIES:assert q['hits']<=q['budget']
        gained=q['gold']&q['cases']-b['cases'];lost=q['gold']&b['cases']-q['cases']
        per_query.append(dict(cohort=group,run_id=run,query_case=query,policy=policy,evaluated_search_queries=q['queries'],unknown_search_queries=q['missing'],quality_status='UNKNOWN' if q['missing'] else 'EVALUATED',
            b0_hit_budget=q['budget'],selected_hits=q['hits'],unused_budget=q['budget']-q['hits'],budget_within=q['hits']<=q['budget'],queries_over10=q['over10'],pairs=q['pairs'],unique_candidate_cases=len(q['cases']),
            gold_total=len(q['gold']),gold_selected=len(q['gold']&q['cases']),gold_gained_vs_b0='|'.join(sorted(gained)),gold_lost_vs_b0='|'.join(sorted(lost)),
            historical_tp_total=len(q['tp']),historical_tp_accessible=len(q['tp']&q['cases']),historical_tp_cite_paths=q['tp_paths'],all_queries_saturated=q['all_full'],seed_preserved=q['seed_preserved']))
        for candidate in sorted(q['gold']):
            paths=[r for r in gold_paths if (r['run_id'],r['query_case'],r['policy'],r['gold_candidate_case'])==(run,query,policy,candidate)]
            gold_summary.append(dict(cohort=group,run_id=run,query_case=query,policy=policy,gold_candidate_case=candidate,b0_accessible=candidate in b['cases'],seed_accessible=candidate in s['cases'],selected=candidate in q['cases'],new_unique_vs_b0=candidate in gained,lost_vs_b0=candidate in lost,
                selected_search_query_ids='|'.join(r['search_query_id'] for r in paths if r['selected']),lost_b0_path_query_ids='|'.join(r['search_query_id'] for r in paths if r['b0_refs'] and not r['selected']),lost_b0_ref_count=sum(len(r['lost_b0_refs'].split('|')) for r in paths if r['lost_b0_refs'])))
    comparisons=[];cost_rows=[]
    for group in dict.fromkeys(r['cohort'] for r in records):
        for policy in POLICIES:
            rows=[r for r in per_query if r['cohort']==group and r['policy']==policy]
            comparisons.append(dict(cohort=group,policy=policy,query_cases=len(rows),expected_search_queries=sum(r['cohort']==group for r in records),evaluated_search_queries=sum(r['evaluated_search_queries'] for r in rows),unknown_search_queries=sum(r['unknown_search_queries'] for r in rows),
                b0_hit_budget=sum(r['b0_hit_budget'] for r in rows),selected_hits=sum(r['selected_hits'] for r in rows),pairs=sum(r['pairs'] for r in rows),unique_candidate_cases_by_query_case=sum(r['unique_candidate_cases'] for r in rows),queries_over10=sum(r['queries_over10'] for r in rows),
                gold_selected=sum(r['gold_selected'] for r in rows),gold_total=sum(r['gold_total'] for r in rows),gold_gained_vs_b0=sum(len(r['gold_gained_vs_b0'].split('|')) for r in rows if r['gold_gained_vs_b0']),gold_lost_vs_b0=sum(len(r['gold_lost_vs_b0'].split('|')) for r in rows if r['gold_lost_vs_b0']),historical_tp_accessible=sum(r['historical_tp_accessible'] for r in rows),historical_tp_total=sum(r['historical_tp_total'] for r in rows)))
            values=costs[group,policy]
            cost_rows.append(dict(cohort=group,policy=policy,**{key:values[key] for key in sorted({k for v in costs.values() for k in v})},shared_navigation_known_usd=float(shared[group]['known_cost_usd']),new_pair_cost='UNKNOWN',counterfactual_total_cost='UNKNOWN'))
    gates={}
    for policy in BUDGET_POLICIES:
        complete=[r for r in per_query if r['policy']==policy and r['cohort']!='006926_partial_audit']
        gain={g:sum(len(r['gold_gained_vs_b0'].split('|')) for r in complete if r['cohort']==g and r['gold_gained_vs_b0']) for g in ('Production_complete','E1_complete')}
        loss={g:sum(len(r['gold_lost_vs_b0'].split('|')) for r in complete if r['cohort']==g and r['gold_lost_vs_b0']) for g in ('Production_complete','E1_complete')}
        membership=bool(comparator_exact and any(gain.values()) and not any(loss.values()) and all(not r['unknown_search_queries'] and r['budget_within'] and r['seed_preserved'] for r in complete))
        gates[policy]=dict(gold_gained_by_cohort=gain,gold_lost_by_cohort=loss,membership_gate=membership,eligible_sequential_proposal=membership and policy.startswith('sequential_'),architectural_simulation_only=policy.startswith('foresight_'))
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('POLICY_COMPARISON.csv',comparisons),('PER_QUERY_CASE.csv',per_query),('BUDGET_TRACE.csv',budget_trace),('GOLD_PATHS.csv',gold_paths),('GOLD_SUMMARY.csv',gold_summary),('EVIDENCE_DIFF.csv',evidence),('REMOVED_REFS.csv',removed),('ADDED_HITS.csv',added),('HISTORICAL_COST_PARTITION.csv',cost_rows)]:write_csv(output_dir/name,data)
    summary=dict(records=len(records),comparators_bitwise_match_r23=comparator_exact,comparator_mismatches=lock['comparator_mismatches'],budget_unknown_search_queries=lock['budget_unknown_search_queries'],selection_checksum=lock['selection_checksum'],config_checksum=lock['config_checksum'],gates=gates,
        source_resolve=dict(Counter(r['source_resolve'] for r in added)),wall_s=time.perf_counter()-wall,cpu_s=time.process_time()-cpu,new_requests=0,new_tokens=0,new_cost=0,tradeoff_eligible_gate=False,limitation='Fixed tape only; live future queries, new ref authority, fitted bytes, verdict and new-pair USD UNKNOWN')
    (output_dir/'EVALUATION_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    (output_dir/'SELECTION_LOCK.json').write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2));print(json.dumps(comparisons,indent=2));return not comparator_exact

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--results-dir',type=Path,required=True);p.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    a=p.parse_args();raise SystemExit(run(a.artifact_root,a.results_dir,a.output_dir))
