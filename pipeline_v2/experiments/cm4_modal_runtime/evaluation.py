"""Offline-only gold evaluation; never imported by provider/model execution."""
from pathlib import Path
import json
from hashlib import sha256
from .bundle import read_json,write_once,digest

LABELS='data/task1_train_files_2026/clean_task1_train_labels_2026.json'


def _gold(root,query):
    labels=read_json(Path(root)/LABELS)
    key=query if query in labels else query.removesuffix('.txt')
    return {str(case) if str(case).endswith('.txt') else str(case)+'.txt' for case in labels[key]}


def _coverage(cases,gold):
    cases=set(cases)
    return {'case_count':len(cases),'gold_count':len(cases&gold),'gold_ids':sorted(cases&gold),
            'missing_gold_ids':sorted(gold-cases)}


def evaluate_matched(result,gold):
    if result.get('status')!='complete' or result.get('controller_requests')!=0 or result.get('gold_loaded') is not False:
        raise ValueError('Matched evaluation requires complete sealed zero-controller results')
    rows=[];aggregate={mode:{} for mode in ('source_only','dual')}
    def record(mode,stage,ids):
        aggregate[mode].setdefault(stage,set()).update(ids)
        return _coverage(ids,gold)
    for query in result['queries']:
        row={'source_need_ref':query['source_need_ref'],'arms':{}}
        for mode,observation in query['arms'].items():
            branches=('source',) if mode=='source_only' else tuple(query['channels'])
            stages={}
            for channel in ('case_bm25','passage_bm25','dense_passage'):
                ids={hit['case_id'] for b in branches for hit in query['channels'][b][channel]}
                stages[channel]=record(mode,channel,ids)
            dual=observation['dual_retrieval']
            for stage,ids in [('branch_union',dual['case_union']),('fused_pool',dual['rerank_pool']),
                              ('rerank_scored',{p['case_id'] for p in dual['scored_passages']}),
                              ('shortlist',{p['case_id'] for p in observation['hits']})]:
                stages[stage]=record(mode,stage,ids)
            stages['shortlist_passages']=len(observation['hits'])
            row['arms'][mode]=stages
        rows.append(row)
    return {'kind':'retrieval_diagnostic_not_final_prediction','query_case':result['query_case'],
            'paired_queries':len(rows),'per_need':rows,
            'aggregate':{mode:{stage:_coverage(ids,gold) for stage,ids in stages.items()}
                         for mode,stages in aggregate.items()},
            'physical_usage_shared_once':result['usage'],
            'prior_admission_preserved':result.get('prior_admission_preserved'),
            'usage_scope':result.get('usage_scope','current run provider usage'),
            'controller_requests':0,'final_selected_count':None,
            'limits':'No final legal judgment in T1. Shared pointwise scores applied to each pool50/top10 arm.',
            'elapsed_seconds':result.get('new_elapsed_seconds')}


def evaluate_fresh(result,terminal_review,gold):
    if terminal_review.get('gold_included') is not False or terminal_review['query_id']!='053591.txt':
        raise ValueError('Unexpected final review identity/gold payload')
    predicted=set(terminal_review['prediction'])
    if predicted!=set(result['prediction']):raise ValueError('Final result/review prediction differs')
    tp=len(predicted&gold);fp=len(predicted-gold);fn=len(gold-predicted)
    counters=terminal_review.get('query_review',{}).get('counters',{})
    return {'kind':'final_model_workflow_decisions','run_status':result.get('status'),
            'prediction':sorted(predicted),'selected_count':len(predicted),'tp':tp,'fp':fp,'fn':fn,
            'precision':tp/(tp+fp) if tp+fp else 0,'recall':tp/(tp+fn) if tp+fn else 0,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0,
            'pending_pairs':counters.get('passage_review_pending_pairs'),
            'finalized_pairs':counters.get('passage_review_finalized_pairs'),
            'citation_summary':terminal_review.get('citation_summary'),
            'cost':result.get('cost'),'components':result.get('components'),'cache':result.get('cache'),
            'error':result.get('error'),'whole_case_complete':result.get('whole_case_complete'),
            'new_known_cost_floor':result.get('new_known_cost_floor'),
            'unknown_cost':result.get('unknown_cost'),'discovery_case':True,
            'limits':'Benchmark counts do not establish that every model reason is legally correct; inspect refs and source packets.'}


def evaluate_query_compare(result,gold):
    supplemented=result.get('evaluation_design')=='supplemented_variants_not_controlled'
    if(result.get('status')!='complete'or result.get('controller_requests')!=4
            or result.get('gold_loaded')is not False or len(result.get('queries',[]))!=4):
        raise ValueError('Four-arm evaluation requires complete fixed-input results with new generation receipts')
    aggregate={name:{}for name in ('A','B','C','D')};rows=[]
    def record(arm,stage,ids):
        ids=set(ids);aggregate[arm].setdefault(stage,set()).update(ids)
        return _coverage(ids,gold)
    for query in result['queries']:
        inputs=query['arm_inputs'];generation=query['generation']
        if(inputs['A']['model_text']!=inputs['B']['model_text']
                or inputs['C']['model_text']!=inputs['D']['model_text']
                or inputs['C']['model_text']!=generation['retrieval_query']
                or inputs['A']['source']!=inputs['C']['source']
                or inputs['B']['source']!=inputs['D']['source']
                or generation.get('origin')!='fixed_input_experiment_generation'
                or not generation.get('raw_sha256')or not generation.get('call_id')):
            raise ValueError('Four-arm fixed-input/generation bindings differ')
        row={'source_need_ref':query['source_need_ref'],'source_span':query['source_span'],
             'attribution_selection':query['manual_attribution']['selection_origin'],
             'attribution_changes_text':query['attribution_changes_text'],'arms':{}}
        for arm,observation in query['arms'].items():
            stages={}
            for branch,channels in query['channels'][arm].items():
                for channel in ('case_bm25','passage_bm25','dense_passage'):
                    stages[branch+':'+channel]=record(arm,branch+':'+channel,[r['case_id']for r in channels[channel]])
            details=observation['dual_retrieval']
            for stage,ids in [('branch_union',details['case_union']),('fused_pool',details['rerank_pool']),
                              ('rerank_scored',[p['case_id']for p in details['scored_passages']]),
                              ('shortlist',[p['case_id']for p in observation['hits']])]:
                stages[stage]=record(arm,stage,ids)
            stages['shortlist_passages']=len(observation['hits']);row['arms'][arm]=stages
        row['comparisons']={left+'â†’'+right:{stage:{
            'gold_gained':sorted(set(row['arms'][right][stage]['gold_ids'])-set(row['arms'][left][stage]['gold_ids'])),
            'gold_lost':sorted(set(row['arms'][left][stage]['gold_ids'])-set(row['arms'][right][stage]['gold_ids']))}
            for stage in ('branch_union','fused_pool','rerank_scored','shortlist')}
            for left,right in [('A','B'),('A','C'),('C','D'),('A','D')]}
        for left,right in [('A','B'),('A','C'),('C','D'),('A','D')]:
            before=set(query['arms'][left]['dual_retrieval']['rerank_pool'])
            after=set(query['arms'][right]['dual_retrieval']['rerank_pool'])
            row['comparisons'][left+'â†’'+right]['pool_retention']={
                'before_count':len(before),'after_count':len(after),'retained_count':len(before&after),
                'fraction_of_before':len(before&after)/len(before)if before else None,
                'lost_ids':sorted(before-after),'gained_ids':sorted(after-before)}
        if supplemented:
            row['variant_differences']=row.pop('comparisons')
        rows.append(row)
    return {'kind':'supplemented_variants_diagnostic_not_controlled'if supplemented else 'four_arm_fixed_input_discovery_not_final_prediction',
            'causal_attribution_allowed':False,'per_need':rows,
            'aggregate':{name:{stage:_coverage(ids,gold)for stage,ids in stages.items()}for name,stages in aggregate.items()},
            'physical_usage_shared_once':{'controller':result['controller_usage'],'helpers':result['usage']},
            'final_selected_count':None,'target_specific_gold':'unavailable; per-need counts use case-level gold',
            'header_only_and_useful_body_review':'pending source-grounded manual review; no heuristic or model judge added',
            'manual_supports_are_not_historical_model_selections':True,
            'limits':('Context, query wording and token cap are supplemental changes, not isolated causal controls. '
                      'Variant differences are descriptive; fresh separately measures integrated final selections.')if supplemented else
                     'Fixed-input query-generation experiment, not integrated survey test. Fresh separately measures final selections.',
            'elapsed_seconds':result['new_elapsed_seconds']}


def collect_terminal_review(package,root):
    """Explicit AG read-only blob fetch after a saved CPU result; no model call."""
    from .handoff_prepare import inspect_package
    from .handoff_operator import client
    package=Path(package);plan=inspect_package(package,root=root,require_worktree=False)
    envelope=read_json(package/'execution/result.json');result=envelope['result']['result']
    if plan['stage']not in('fresh-case','catalog-recovery','query-replay','query-replay-retry'):raise ValueError('Terminal review fetch is for fresh/continued/replayed stage')
    ref=result['terminal_review'];path=package/'execution/terminal-review.json'
    if path.exists():raw=path.read_bytes()
    else:
        modal=client(plan);volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name=plan['environment'])
        chunks=[];size=0
        for chunk in volume.read_file('runs/'+plan['target_run_id']+'/blobs/'+ref['sha256']):
            size+=len(chunk)
            if size>ref['bytes']:raise ValueError('Remote terminal review exceeds sealed size')
            chunks.append(chunk)
        raw=b''.join(chunks)
    if len(raw)!=ref['bytes'] or sha256(raw).hexdigest()!=ref['sha256']:
        raise ValueError('Terminal review blob differs from CPU result binding')
    if not path.exists():
        with path.open('xb') as stream:stream.write(raw)
    return path


def evaluate_package(package,root):
    from .handoff_prepare import inspect_package
    package=Path(package);plan=inspect_package(package,root=root,require_worktree=False)
    envelope=read_json(package/'execution/result.json')
    value=envelope['result']
    if value['bundle_id']!=plan['bundle_id'] or value['run_id']!=plan['target_run_id']:
        raise ValueError('Collected result differs from sealed package')
    result=value['result'];gold=_gold(root,'053591.txt')
    if plan['stage']in ('attribution-query-compare','attribution-query-supplement'):evaluation=evaluate_query_compare(result,gold)
    elif plan['stage']in('retrieval-compare','retrieval-compare-retry','retrieval-compare-pin-retry'):evaluation=evaluate_matched(result,gold)
    elif plan['stage']in('fresh-case','catalog-recovery','query-replay','query-replay-retry'):evaluation=evaluate_fresh(result,read_json(package/'execution/terminal-review.json'),gold)
    else:raise ValueError('Unsupported evaluation stage')
    report={'stage':plan['stage'],'bundle_id':plan['bundle_id'],'result_sha256':digest(package/'execution/result.json'),
            'gold_source_sha256':digest(Path(root)/LABELS),'evaluation':evaluation,'new_model_calls':0}
    path=package/'execution/evaluation.json'
    if path.exists():
        if read_json(path)!=report:raise ValueError('Saved evaluation changed')
    else:write_once(path,report)
    return report
