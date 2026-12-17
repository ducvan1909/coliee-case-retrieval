"""Post-label diagnostic metrics; no selection policy or new retrieval."""
import argparse
from collections import defaultdict, Counter
from math import isfinite
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import read, write_csv


def ordered(rows):
    if any(type(row.get('score')) not in (int,float) or not isfinite(row['score']) for row in rows):
        raise ValueError('Invalid historical scores')
    return sorted(rows,key=lambda row:(-row['score'],row['case_rank'],row['hit_ref']))


def aggregate(rows, method):
    groups=defaultdict(list)
    for row in ordered(rows): groups[row['case_id']].append(row)
    values=[]
    for case, hits in groups.items():
        n=int(method[-1]) if method.startswith(('mean_top','evidence_top')) else 1
        if method.startswith('mean_top') and len(hits)<n: continue
        score=sum(row['score'] for row in hits[:n])/n if method.startswith('mean_top') else hits[0]['score']
        values.append((case,score,hits[:n]))
    # Stable first-best passage tie-break preserves runtime ordering for max.
    return sorted(values,key=lambda item:(-item[1],item[2][0]['case_rank'],item[2][0]['hit_ref']))


def metrics(case_order,gold):
    gold=set(gold); first=next((rank for rank,case in enumerate(case_order,1) if case in gold),None)
    return {'reciprocal_rank_first_gold':1/first if first else 0,
            'gold_denominator':len(gold), 'eligible_gold':len(gold&set(case_order)),
            **{f'recall_at_{k}':len(gold&set(case_order[:k]))/len(gold) if gold else 'UNKNOWN' for k in (5,10,15,20)}}


def jaccard(left,right):
    left,right=set(left),set(right)
    return len(left&right)/len(left|right) if left|right else 1.


def _ids(item):
    return {key:item[key] for key in ('cohort','run_id','query_case','search_query_id','need_id','event_seq')}


def actual_search_query(item):
    args=item['action'].get('args',{})
    return ((args.get('_m6_need') or {}).get('retrieval_query')
            or args.get('retrieval_query') or args.get('text',''))


def run(pack_path,output_dir):
    output_dir=Path(output_dir);records=read(pack_path)['records']
    journey,rerank,aggregation,redundancy=[],[],[],[]
    by_case=defaultdict(list)
    for item in records: by_case[item['run_id'],item['query_case']].append(item)
    for items in by_case.values():
        items.sort(key=lambda item:item['event_seq'])
        known=[item for item in items if item['status']=='MEASURED']
        union_all=set(case for item in known for case in item['observation']['dual_retrieval']['rerank_pool'])
        seen_cases,seen_passages,seen_gold=set(),set(),set()
        texts,needs=[],[]
        for item in items:
            ids=_ids(item); gold=set(item['gold'])
            if item['status']!='MEASURED':
                for case in sorted(gold):journey.append({**ids,'gold_candidate_case':case,'status':'UNKNOWN'})
                rerank.append({**ids,'status':'UNKNOWN'})
                redundancy.append({**ids,'scope':'SEARCH_QUERY','status':'UNKNOWN'})
                aggregation.append({**ids,'scope':'SEARCH_QUERY','status':'UNKNOWN'})
                continue
            obs=item['observation'];rows=ordered(item['scored_passages']);pool=obs['dual_retrieval']['rerank_pool']
            ranks={case:rank for rank,case in enumerate(dict.fromkeys(row['case_id'] for row in rows),1)}
            query=actual_search_query(item)
            for case in sorted(gold):
                hits=[row for row in rows if row['case_id']==case]
                best=hits[0] if hits else None
                channels=[row for row in item['raw_channels'] if row['case_id']==case]
                accesses=[action for action in item['review_actions'] if action.get('candidate_case')==case and action['status']=='success']
                conclusions=[action for action in accesses if action['action']['action']=='conclude_candidate']
                journey.append({**ids,'gold_candidate_case':case,'status':'MEASURED',
                    'search_query_text':query,
                    'search_query_sha256':__import__('hashlib').sha256(query.encode()).hexdigest(),
                    'raw_retrieval':bool(channels) if item['raw_channels'] else 'UNKNOWN',
                    'raw_channel_ranks':'|'.join(f"{row['branch']}:{row['channel']}:{row['rank']}" for row in channels),
                    'in_union':case in obs['dual_retrieval']['case_union'],'in_rerank_pool':case in pool,
                    'in_scored_pool':bool(hits),'scored_passage_count':len(hits),
                    'best_passage_rank':best['source_rank'] if best else 'UNKNOWN',
                    'best_score':best['score'] if best else 'UNKNOWN','unique_candidate_rank':ranks.get(case,'UNKNOWN'),
                    **{f'score_gap_to_rank_{k}':rows[k-1]['score']-best['score'] if best and len(rows)>=k else 'UNKNOWN' for k in (1,5,10)},
                    'evidence_refs':'|'.join(row['hit_ref'] for row in hits),
                    'source_spans':'|'.join(f"{row['source_hash']}:{row['span_bytes']}" for row in hits),
                    'shortlisted':case in item['candidates'],'review_access':bool(accesses),
                    'historical_verdict_args':str([action['action']['args'] for action in conclusions]) if conclusions else 'UNKNOWN',
                    'raw_event_path':item['db_path']})
            scores=[row['score'] for row in rows];freq=Counter(scores)
            helper=item['helper'];tokens=set(re.findall(r'\w+',query.lower()))
            rerank.append({**ids,'status':'MEASURED','passages':len(rows),'unique_cases':len(ranks),
                'scope':'SEARCH_QUERY',
                'duplicate_case_passages':len(rows)-len(ranks),'equal_score_pairs':sum(n*(n-1)//2 for n in freq.values()),
                'score_min':min(scores) if scores else 'UNKNOWN','score_max':max(scores) if scores else 'UNKNOWN',
                'score_ge_099':sum(score>=.99 for score in scores),
                'cutoff_gap_10_11':scores[9]-scores[10] if len(scores)>10 else 'UNKNOWN',
                'search_query_chars':len(query),
                'rerank_query_chars':len(helper['query']) if isinstance(helper.get('query'),str) else 'UNKNOWN',
                'helper_status':helper['status'],
                'helper_request_id':helper.get('request_id','UNKNOWN'),
                'truncation':helper.get('truncation','UNKNOWN'),
                'document_min_chars':min((len(row['source']['text']) for row in rows),default='UNKNOWN') if all('text' in row['source'] for row in rows) else 'UNKNOWN',
                'document_max_chars':max((len(row['source']['text']) for row in rows),default='UNKNOWN') if all('text' in row['source'] for row in rows) else 'UNKNOWN'})
            for case in sorted(gold):
                gold_rows=[row for row in rows if row['case_id']==case]
                if not gold_rows:continue
                best=gold_rows[0];gold_text=best['source'].get('text')
                control_ranks={rank for rank in (1,5,10,best['source_rank']-1) if 1<=rank<=len(rows)}
                non_gold=[row for row in rows if row['case_id'] not in gold and 'text' in row['source']]
                closest=None
                if gold_text is not None and non_gold:
                    closest=max(non_gold,key=lambda row:jaccard(re.findall(r'\w+',gold_text.lower()),re.findall(r'\w+',row['source']['text'].lower())))
                    control_ranks.add(closest['source_rank'])
                for rank in sorted(control_ranks):
                    control=rows[rank-1];control_text=control['source'].get('text')
                    rerank.append({**ids,'scope':'GOLD_CONTROL','gold_candidate_case':case,
                        'gold_hit_ref':best['hit_ref'],'gold_source_hash':best['source_hash'],'gold_span':str(best['span_bytes']),
                        'gold_rank':best['source_rank'],'gold_score':best['score'],
                        'control_case':control['case_id'],'control_hit_ref':control['hit_ref'],
                        'control_rank':rank,'control_score':control['score'],'score_margin':control['score']-best['score'],
                        'control_is_lexical_nearest_nongold':closest is not None and control['hit_ref']==closest['hit_ref'],
                        'gold_query_token_jaccard':jaccard(tokens,re.findall(r'\w+',gold_text.lower())) if gold_text is not None else 'UNKNOWN',
                        'control_query_token_jaccard':jaccard(tokens,re.findall(r'\w+',control_text.lower())) if control_text is not None else 'UNKNOWN',
                        'gold_passage_chars':len(gold_text) if gold_text is not None else 'UNKNOWN',
                        'control_passage_chars':len(control_text) if control_text is not None else 'UNKNOWN',
                        'semantic_alignment':'UNKNOWN_AGENT_REVIEW_REQUIRED'})
            for method in ('unique_best','max','evidence_top2','evidence_top3','mean_top2','mean_top3'):
                ranking=aggregate(rows,method);order=[value[0] for value in ranking]
                aggregation.append({**ids,'scope':'SEARCH_QUERY','method':method,'knowledge':'CURRENT_ONLY',
                    'eligible_candidates':len(order),'all_scored_candidates':len(ranks),
                    'insufficient_passage_candidates':len(ranks)-len(order),
                    'candidate_order':'|'.join(order),**metrics(order,gold)})
            aggregation.append({**ids,'scope':'SEARCH_QUERY','method':'passage_rank_current',
                'knowledge':'CURRENT_ONLY','eligible_candidates':len(ranks),'passages':len(rows),
                'rank_unit':'PASSAGE','candidate_order':'|'.join(row['case_id'] for row in rows),
                **metrics([row['case_id'] for row in rows],gold)})
            cases=set(pool);passages=set(row['hit_ref'] for row in rows);found=gold&cases
            others=set(case for other in known if other is not item for case in other['observation']['dual_retrieval']['rerank_pool'])
            redundancy.append({**ids,'scope':'SEARCH_QUERY','knowledge':'FULL_FUTURE_DIAGNOSTIC_FOR_LOO',
                'exact_query_duplicate':query in texts,'same_need_duplicate':item['need_id'] in needs,
                'marginal_pool_cases':len(cases-seen_cases),'marginal_pool_gold':len(found-seen_gold),
                'marginal_passages':len(passages-seen_passages),'candidate_jaccard_past':jaccard(cases,seen_cases),
                'passage_jaccard_past':jaccard(passages,seen_passages),
                'loo_gold_lost':'|'.join(sorted((gold&union_all)-(gold&others))),
                'cost':'UNKNOWN_NOT_ALLOCATED_IN_THIS_SCRIPT'})
            for previous in known:
                if previous['event_seq']>=item['event_seq']: break
                pq=actual_search_query(previous)
                redundancy.append({**ids,'scope':'PAIR','other_search_query_id':previous['search_query_id'],
                    'token_jaccard':jaccard(tokens,re.findall(r'\w+',pq.lower())),
                    'candidate_jaccard':jaccard(cases,previous['observation']['dual_retrieval']['rerank_pool']),
                    'passage_jaccard':jaccard(passages,[row['hit_ref'] for row in previous['scored_passages']])})
            seen_cases|=cases;seen_passages|=passages;seen_gold|=found;texts.append(query);needs.append(item['need_id'])
        if not known: continue
        gold=set(items[0]['gold']);rf=defaultdict(float)
        for item in known:
            order=list(dict.fromkeys(row['case_id'] for row in ordered(item['scored_passages'])))
            for rank,case in enumerate(order,1): rf[case]+=1/(60+rank)
        order=sorted(rf,key=lambda case:(-rf[case],case))
        aggregation.append({**_ids(items[0]),'scope':'QUERY_CASE','method':'cross_query_rrf_k60',
            'knowledge':'FULL_FUTURE_DIAGNOSTIC','status':'MEASURED' if len(known)==len(items) else 'PARTIAL_UNKNOWN',
            'known_search_queries':len(known),'all_search_queries':len(items),
            'eligible_candidates':len(order),'candidate_order':'|'.join(order),**metrics(order,gold)})
        for method in ('unique_best','max','evidence_top2','evidence_top3','mean_top2','mean_top3'):
            rankings=[aggregate(ordered(item['scored_passages']),method) for item in known]
            summary={**_ids(items[0]),'scope':'QUERY_CASE_UNION','method':method,'knowledge':'FULL_FUTURE_DIAGNOSTIC',
                'status':'MEASURED' if len(known)==len(items) else 'PARTIAL_UNKNOWN',
                'known_search_queries':len(known),'all_search_queries':len(items),
                'gold_denominator':len(gold),'eligible_candidates':len({v[0] for ranking in rankings for v in ranking}),
                'mrr_first_gold_macro_queries':sum(metrics([v[0] for v in ranking],gold)['reciprocal_rank_first_gold'] for ranking in rankings)/len(known)}
            for k in (5,10,15,20):
                union={v[0] for ranking in rankings for v in ranking[:k]}
                summary[f'gold_at_{k}']=len(union&gold)
                summary[f'recall_at_{k}']=len(union&gold)/len(gold) if gold else 'UNKNOWN'
                summary[f'pairs_at_{k}']=sum(len(ranking[:k]) for ranking in rankings)
                summary[f'evidence_hits_at_{k}']=sum(len(v[2]) for ranking in rankings for v in ranking[:k])
            aggregation.append(summary)
    summaries=[row for row in aggregation if row.get('scope')=='QUERY_CASE_UNION']
    for cohort in sorted({row['cohort'] for row in summaries}):
        for method in sorted({row['method'] for row in summaries}):
            cases=[row for row in summaries if row['cohort']==cohort and row['method']==method]
            denominator=sum(row['gold_denominator'] for row in cases)
            summary={'cohort':cohort,'scope':'COHORT_QUERY_CASE_UNION','method':method,
                'knowledge':'FULL_FUTURE_DIAGNOSTIC','gold_denominator':denominator,'query_cases':len(cases),
                'status':'MEASURED' if all(row['status']=='MEASURED' for row in cases) else 'PARTIAL_UNKNOWN'}
            for k in (5,10,15,20):
                found=sum(row[f'gold_at_{k}'] for row in cases)
                summary[f'gold_at_{k}']=found;summary[f'recall_at_{k}']=found/denominator if denominator else 'UNKNOWN'
                summary[f'pairs_at_{k}']=sum(row[f'pairs_at_{k}'] for row in cases)
                summary[f'evidence_hits_at_{k}']=sum(row[f'evidence_hits_at_{k}'] for row in cases)
            aggregation.append(summary)
    for name,data in [('GOLD_JOURNEY',journey),('RERANKER_DIAGNOSTICS',rerank),
                      ('CANDIDATE_AGGREGATION',aggregation),('QUERY_REDUNDANCY',redundancy)]:
        write_csv(output_dir/(name+'.csv'),data)
    return {name:len(data) for name,data in [('journey',journey),('reranker',rerank),('aggregation',aggregation),('redundancy',redundancy)]}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--pack',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    args=parser.parse_args();print(run(args.pack,args.output_dir))
