"""Main-owned evaluator. Reads labels only after immutable selection verification.

No selector invocation, score imputation, new retrieval, tokenization download or
inference. Historical helper pair-token lengths apply only to identical inputs
within the same search query; new scores remain UNKNOWN.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint

HERE=Path(__file__).parent
METHODS=('baseline','rrf_k20','quota10','protect5_agreement')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def hash_file(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def write_csv(name,rows):
    keys=list(dict.fromkeys(key for row in rows for key in row))
    with (HERE/(name+'.csv')).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=keys);writer.writeheader();writer.writerows(rows)

def checked_selection():
    lock=read(HERE/'SELECTION_LOCK.json')
    path=HERE/'RESULTS/FROZEN_SELECTIONS.json'
    if hash_file(path)!=lock['output_file_sha256']:raise ValueError('Frozen selection file changed')
    frozen=read(path)
    if fingerprint(frozen)!=lock['selection_sha256']:raise ValueError('Selection checksum changed')
    if hash_file(HERE/'FUSION_CONFIG.json')!=lock['config_sha256']:raise ValueError('Config changed after lock')
    for name,digest in lock['code_sha256'].items():
        if hash_file(HERE/name)!=digest:raise ValueError('Selection code changed: '+name)
    if not lock['locked_before_evaluator']:raise ValueError('Unfrozen experiment')
    if len(frozen)!=86 or len({(r['run_id'],r['query_case'],r['search_query_id']) for r in frozen})!=86:
        raise ValueError('Incomplete or duplicate frozen scope')
    return frozen,lock

def canonical_leads(rows):
    return [{k:v for k,v in row.items() if k not in ('case_rank','preview')} for row in rows]

def source_info(row,artifact_root,cache):
    case=row['case_id']
    if case not in cache:
        path=artifact_root/'data/task1_train_files_2026/cases'/case
        cache[case]=path.read_bytes() if path.exists() else None
    raw=cache[case]
    if raw is None:return {'status':'UNKNOWN_SOURCE_MISSING'}
    span=row.get('span_bytes');digest=row.get('source_hash')
    if (not isinstance(span,list) or len(span)!=2 or any(type(v) is not int for v in span)
        or not 0<=span[0]<span[1]<=len(raw) or sha256(raw).hexdigest()!=digest):
        raise ValueError('Candidate source hash/span mismatch')
    content=raw[span[0]:span[1]];text=content.decode('utf-8')
    return {'status':'MEASURED','bytes':len(content),'chars':len(text),'text_sha256':sha256(content).hexdigest()}

def token_lookup(historical):
    helper=historical.get('helper') or {};receipt=helper.get('receipt') or {}
    documents=helper.get('documents') or [];tokens=receipt.get('pair_tokens') or []
    known=defaultdict(set)
    if helper.get('status')=='MEASURED' and len(documents)==len(tokens):
        for text,count in zip(documents,tokens):
            if type(count) is int and count>0:known[sha256(text.encode()).hexdigest()].add(count)
    return {digest:next(iter(values)) for digest,values in known.items() if len(values)==1}

def run(source_pack,artifact_root):
    wall=time.perf_counter();cpu=time.process_time()
    frozen,lock=checked_selection()  # MUST precede opening the labelled source.
    historical_pack=read(source_pack)
    manifest=read(HERE.parent/'cm4_quality_r2_5/DATA_MANIFEST.json')
    if hash_file(source_pack)!=manifest['evidence_pack_sha256']:raise ValueError('Historical pack changed')
    historical={(r['run_id'],r['query_case'],r['search_query_id']):r for r in historical_pack['records']}
    if set(historical)!={(r['run_id'],r['query_case'],r['search_query_id']) for r in frozen}:raise ValueError('Scope mismatch')
    # Historical prediction is an evaluator-only risk annotation, never a feature.
    inventory=read(artifact_root/'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    predictions={(r['run_id'],r['query_case']):set(r['prediction']) for r in inventory}
    pool_rows,gold_rows,displaced_rows,cost_rows=[],[],[],[]
    cases=defaultdict(lambda:{'gold':set(),'baseline':set(),'variants':defaultdict(set),'queries':0})
    cache={};all_known=True;source_unknown=0;cap_pass=True;retained_evidence_pass=True
    for frozen_record in frozen:
        key=tuple(frozen_record[k] for k in ('run_id','query_case','search_query_id'))
        h=historical[key];gold=set(h['gold']);cohort=h['cohort']
        ids={k:h[k] for k in ('cohort','run_id','query_case','search_query_id','need_id','event_seq')}
        case_key=(cohort,key[0],key[1]);cases[case_key]['gold']=gold;cases[case_key]['queries']+=1
        if frozen_record['status']!='RECONSTRUCTED':
            all_known=False
            for method in METHODS:
                pool_rows.append(dict(**ids,method=method,status='UNKNOWN',reason=frozen_record.get('reason','Missing evidence')))
                cost_rows.append(dict(**ids,method=method,status='UNKNOWN',new_reranker_score='UNKNOWN'))
                for candidate in sorted(gold):gold_rows.append(dict(**ids,method=method,gold_candidate_case=candidate,status='UNKNOWN'))
            continue
        baseline=frozen_record['selections']['baseline'];base_pool=baseline['pool'];base_set=set(base_pool)
        base_rank={case:i+1 for i,case in enumerate(base_pool)}
        base_leads=baseline['passages'];base_refs={p['hit_ref'] for p in base_leads}
        historical_refs={p['hit_ref'] for p in h['scored_passages']}
        baseline_hits={p['hit_ref'] for p in h['observation']['hits']}
        cases[case_key]['baseline']|=base_set
        tokens=token_lookup(h)
        branches=frozen_record['input']['branches']
        branch_ranks={case:{name:i+1 for name,rows in branches.items() for i,row in enumerate(rows) if row['case_id']==case}
                      for case in {row['case_id'] for rows in branches.values() for row in rows}}
        selector_families={case:{'dense' if channel=='dense_passage' else 'lexical'
            for rows in branches.values() for row in rows if row['case_id']==case for channel in row['channels']}
            for case in branch_ranks}
        for method in METHODS:
            selection=frozen_record['selections'][method];pool=selection['pool'];selected=set(pool)
            passages=selection['passages'];refs={p['hit_ref'] for p in passages}
            ranks={case:i+1 for i,case in enumerate(pool)};new=selected-base_set;removed=base_set-selected
            cap_pass &= len(pool)<=50 and len(pool)==len(selected) and len(pool)==min(50,len(branch_ranks))
            cases[case_key]['variants'][method]|=selected
            retained_exact=all(canonical_leads([p for p in passages if p['case_id']==case])==
                               canonical_leads([p for p in base_leads if p['case_id']==case]) for case in selected&base_set)
            retained_evidence_pass &= retained_exact
            changed_ranks=[case for case in pool if case in base_rank and ranks[case]!=base_rank[case]]
            pool_rows.append(dict(**ids,method=method,status='SIMULATED_FROZEN_SELECTION',pool_size=len(pool),
                baseline_pool_size=len(base_pool),added_cases='|'.join(sorted(new)),removed_cases='|'.join(sorted(removed)),
                added_case_count=len(new),removed_case_count=len(removed),changed_rank_count=len(changed_ranks),
                changed_rank_cases='|'.join(changed_ranks),baseline_order='|'.join(base_pool),variant_order='|'.join(pool),
                passage_count=len(passages),added_refs='|'.join(sorted(refs-base_refs)),removed_refs='|'.join(sorted(base_refs-refs)),
                retained_case_evidence_exact=retained_exact,missing_passage_cases='|'.join(selection['missing_passage_cases']),
                lost_baseline_top10_refs='|'.join(sorted(baseline_hits-refs)),new_top10='UNKNOWN_NOT_RERANKED'))
            for candidate in sorted(new|removed):
                source_passages=[p for p in (passages if candidate in new else base_leads) if p['case_id']==candidate]
                relations=[a['action']['args'].get('citation_relation','UNKNOWN') for a in h['review_actions']
                           if a.get('candidate_case')==candidate and a['action']['action']=='conclude_candidate' and a['status']=='success']
                displaced_rows.append(dict(**ids,method=method,candidate_case=candidate,
                    change='ADDED' if candidate in new else 'DISPLACED',baseline_pool_rank=base_rank.get(candidate,'OUTSIDE_POOL'),
                    variant_pool_rank=ranks.get(candidate,'OUTSIDE_POOL'),branch_ranks=json.dumps(branch_ranks.get(candidate,{}),sort_keys=True),
                    gold=candidate in gold,historical_query_case_tp=candidate in gold and candidate in predictions[key[:2]],
                    historical_review_path_present=candidate in h['candidates'],historical_path_positive='cites_B' in relations,
                    selector_source_families='|'.join(sorted(selector_families.get(candidate,set()))),
                    lead_source_families='|'.join(sorted({'dense' if o['channel']=='dense_passage' else 'lexical'
                        for p in source_passages for o in p['origins'] if o['channel'] in ('case_bm25','passage_bm25','dense_passage')})),
                    historical_path_relations='|'.join(relations),passage_refs='|'.join(p['hit_ref'] for p in source_passages),
                    passage_provenance=json.dumps([{k:p[k] for k in ('hit_ref','source_hash','span_bytes','origins')} for p in source_passages],ensure_ascii=False),
                    replacement_reason={'rrf_k20':'HEAD_EMPHASIS_FIXED_RRF20','quota10':'PROTECTED_BRANCH10_THEN_BASELINE',
                                        'protect5_agreement':'PROTECTED_BRANCH5_THEN_INDEX_FAMILY_AGREEMENT'}.get(method,'BASELINE'),
                    new_verdict='UNKNOWN'))
            union=h['observation']['dual_retrieval']['case_union']
            for candidate in sorted(gold):
                candidate_passages=[p for p in passages if p['case_id']==candidate]
                families={'dense' if o['channel']=='dense_passage' else 'lexical' for p in candidate_passages for o in p['origins']
                          if o['channel'] in ('case_bm25','passage_bm25','dense_passage')}
                gold_rows.append(dict(**ids,method=method,gold_candidate_case=candidate,status='SIMULATED_FROZEN_SELECTION',
                    baseline_in_pool=candidate in base_set,variant_in_pool=candidate in selected,
                    baseline_dual_union_rank=union.index(candidate)+1 if candidate in union else 'NOT_IN_DUAL_UNION',
                    baseline_pool_rank=base_rank.get(candidate,'OUTSIDE_POOL'),variant_pool_rank=ranks.get(candidate,'OUTSIDE_POOL'),
                    branch_ranks=json.dumps(branch_ranks.get(candidate,{}),sort_keys=True),
                    path_change='GAINED' if candidate in new else 'LOST' if candidate in removed else 'RETAINED' if candidate in selected else 'ABSENT',
                    passage_count=len(candidate_passages),source_family_count=len(families),
                    selector_source_family_count=len(selector_families.get(candidate,set())),
                    passage_refs='|'.join(p['hit_ref'] for p in candidate_passages),
                    new_score='UNKNOWN_NEW_CANDIDATE' if candidate in new else 'HISTORICAL_ONLY' if candidate in selected else 'NOT_SELECTED',
                    final_outcome='CENSORED' if cohort=='006926_partial_audit' else 'UNKNOWN_COUNTERFACTUAL'))
            infos={p['hit_ref']:source_info(p,artifact_root,cache) for p in passages}
            source_unknown+=sum(info['status']!='MEASURED' for info in infos.values())
            unscored=refs-historical_refs
            added_tokens=[tokens.get(infos[ref].get('text_sha256')) for ref in refs-base_refs]
            removed_infos={p['hit_ref']:source_info(p,artifact_root,cache) for p in base_leads if p['hit_ref'] not in refs}
            removed_tokens=[tokens.get(info.get('text_sha256')) for info in removed_infos.values()]
            cost_rows.append(dict(**ids,method=method,status='SIMULATED_INPUT_DOCUMENTS',
                baseline_documents=len(base_leads),variant_documents=len(passages),added_documents=len(refs-base_refs),removed_documents=len(base_refs-refs),
                retained_documents=len(refs&base_refs),net_document_change=len(passages)-len(base_leads),
                added_bytes=sum(infos[ref].get('bytes',0) for ref in refs-base_refs),
                removed_bytes=sum(info.get('bytes',0) for info in removed_infos.values()),
                added_chars=sum(infos[ref].get('chars',0) for ref in refs-base_refs),
                source_unknown_documents=sum(info['status']!='MEASURED' for info in infos.values()),
                unscored_documents=len(unscored),new_candidate_scores='UNKNOWN' if new else 'NO_NEW_CANDIDATE',
                additional_pair_tokens=sum(added_tokens) if all(v is not None for v in added_tokens) else 'UNKNOWN',
                additional_token_known_documents=sum(v is not None for v in added_tokens),
                additional_token_unknown_documents=sum(v is None for v in added_tokens),
                removed_pair_tokens=sum(removed_tokens) if all(v is not None for v in removed_tokens) else 'UNKNOWN',
                historical_input_tokens=h['helper'].get('receipt',{}).get('input_tokens','UNKNOWN'),
                historical_padded_input_tokens=h['helper'].get('receipt',{}).get('padded_input_tokens','UNKNOWN'),
                hypothetical_rerank_tokens='UNKNOWN' if any(v is None for v in added_tokens) else 'HISTORICAL_LENGTHS_ONLY_NOT_EXECUTION',
                rerank_latency='UNKNOWN',rerank_cost_usd='UNKNOWN',review_tokens='UNKNOWN',new_top10='UNKNOWN_NOT_RERANKED'))
    case_rows=[]
    for (cohort,run_id,query_case),data in cases.items():
        for method in METHODS:
            original=data['baseline']&data['gold'];selected=data['variants'][method]&data['gold']
            case_rows.append(dict(cohort=cohort,run_id=run_id,query_case=query_case,method=method,
                search_queries=data['queries'],gold_denominator=len(data['gold']),baseline_gold=len(original),pool_gold=len(selected),
                gained_gold='|'.join(sorted(selected-original)),lost_gold='|'.join(sorted(original-selected)),
                baseline_gold_ids='|'.join(sorted(original)),variant_gold_ids='|'.join(sorted(selected)),
                recall=len(selected)/len(data['gold']) if data['gold'] else 'UNKNOWN',
                final_outcome='CENSORED' if cohort=='006926_partial_audit' else 'UNKNOWN_COUNTERFACTUAL'))
    with (HERE/'BASELINE_DIFF.csv').open(encoding='utf-8',newline='') as stream:baseline_diff=list(csv.DictReader(stream))
    fields=('raw_branch_exact','dual_union_exact','pool_exact','passage_exact','missing_exact','dual_scores_exact','documents_exact')
    baseline_exact=len(baseline_diff)==86 and all(row.get(field)=='True' for row in baseline_diff for field in fields)
    # Recheck full native B0 finish using the frozen R1 reconstruction, not inferred new scores.
    from pipeline_v2.reviews.cm4_quality_r1.replay_baseline import reconstruct,forbidden
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    b0_matches=0
    for h in historical.values():
        prepared,scores=reconstruct(h['observation']);result=DualSearch(forbidden).finish(prepared,scores)
        b0_matches+=result.observation==h['observation'] and list(result.candidates)==h['candidates']
    cohort_rows=[]
    for cohort in sorted({row['cohort'] for row in case_rows}):
        for method in METHODS:
            rows=[r for r in case_rows if r['cohort']==cohort and r['method']==method]
            costs=[r for r in cost_rows if r['cohort']==cohort and r['method']==method and r['status']!='UNKNOWN']
            paths=[r for r in gold_rows if r['cohort']==cohort and r['method']==method]
            changed=[r for r in pool_rows if r['cohort']==cohort and r['method']==method and r['status']!='UNKNOWN']
            denominator=sum(r['gold_denominator'] for r in rows);found=sum(r['pool_gold'] for r in rows)
            cohort_rows.append(dict(cohort=cohort,method=method,query_cases=len(rows),gold_denominator=denominator,pool_gold=found,
                baseline_pool_gold=sum(r['baseline_gold'] for r in rows),pool_recall_micro=found/denominator,
                pool_recall_macro=sum(r['recall'] for r in rows)/len(rows),
                gained_gold=sum(len(r['gained_gold'].split('|')) for r in rows if r['gained_gold']),
                lost_gold=sum(len(r['lost_gold'].split('|')) for r in rows if r['lost_gold']),
                gained_gold_paths=sum(r.get('path_change')=='GAINED' for r in paths),lost_gold_paths=sum(r.get('path_change')=='LOST' for r in paths),
                changed_membership_queries=sum(r['added_case_count']>0 for r in changed),
                changed_order_queries=sum(r['variant_order']!=r['baseline_order'] for r in changed),
                added_case_occurrences=sum(r['added_case_count'] for r in changed),displaced_case_occurrences=sum(r['removed_case_count'] for r in changed),
                scorer_documents=sum(r['variant_documents'] for r in costs),added_documents=sum(r['added_documents'] for r in costs),
                removed_documents=sum(r['removed_documents'] for r in costs),unscored_documents=sum(r['unscored_documents'] for r in costs),
                added_bytes=sum(r['added_bytes'] for r in costs),
                additional_token_unknown_documents=sum(r['additional_token_unknown_documents'] for r in costs),
                evidence='SIMULATED_FROZEN_SELECTION',new_top10='UNKNOWN',new_f1='UNKNOWN'))
    complete=[r for r in case_rows if r['cohort']!='006926_partial_audit']
    gates={}
    for method in METHODS[1:]:
        complete_cohorts=[r for r in cohort_rows if r['method']==method and r['cohort']!='006926_partial_audit']
        increased=any(r['gained_gold']>r['lost_gold'] for r in complete_cohorts)
        no_loss=all(not r['lost_gold'] for r in complete if r['method']==method)
        gates[method]={'complete_cohort_unique_gold_increased':increased,'no_complete_query_case_gold_loss':no_loss,
            'eligible_to_propose_future_rerank':bool(increased and no_loss and all_known and baseline_exact and b0_matches==86
                and cap_pass and retained_evidence_pass and source_unknown==0),
            'authorization_to_rerank':False}
    for name,rows in [('POOL_DELTA',pool_rows),('GOLD_PATHS',gold_rows),('DISPLACED_CASES',displaced_rows),
                      ('PASSAGE_COST',cost_rows),('PER_QUERY_CASE',case_rows),('COHORT_SUMMARY',cohort_rows)]:
        write_csv(name,rows)
    summary={'status':'OFFLINE_EVALUATED_NOT_PRODUCTION','selection_sha256':lock['selection_sha256'],
        'locked_code_config_verified':True,'records':len(frozen),'all_records_reconstructed':all_known,
        'baseline_all_stages_exact':baseline_exact,'baseline_downstream_full_observation_matches':b0_matches,
        'pool_cap_and_fill_pass':cap_pass,'retained_case_evidence_exact':retained_evidence_pass,
        'source_unknown_documents':source_unknown,'gates':gates,'cohorts':cohort_rows,
        'historical_helper_ordered_mapping_unknown':sum(h['helper'].get('ordered_mapping_status')!='EXACT' for h in historical.values()),
        'historical_retry_usage_unknown':4,'new_provider_calls':0,'new_retrieval_calls':0,'new_rerank_calls':0,
        'new_input_tokens':0,'new_output_tokens':0,'new_runtime_cost_usd':0,
        'evaluator_wall_seconds':time.perf_counter()-wall,'evaluator_cpu_seconds':time.process_time()-cpu,
        'additional_token_method':'Exact same-search-query helper document SHA256 to actual pair_tokens only; no tokenizer download or estimation',
        'new_rerank_latency':'UNKNOWN','new_rerank_cost':'UNKNOWN','new_review_outcomes':'UNKNOWN'}
    (HERE/'EVALUATION_SUMMARY.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
    return summary

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-pack',type=Path,required=True)
    parser.add_argument('--artifact-root',type=Path,required=True)
    args=parser.parse_args();result=run(args.source_pack,args.artifact_root)
    print(json.dumps({key:result[key] for key in ('records','baseline_all_stages_exact','baseline_downstream_full_observation_matches','gates')},indent=2))
