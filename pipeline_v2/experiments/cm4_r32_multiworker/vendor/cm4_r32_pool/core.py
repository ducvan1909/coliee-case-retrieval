"""Explicit pool synthesis from locked B2 inputs; never strict retrieval replay."""
import json
from math import isfinite
from copy import deepcopy
from pathlib import Path
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import fingerprint,HarnessError
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.context_manager_v2.dual_search import _source_text
CLASSIFICATION='SYNTHESIZED_FROM_LOCKED_B2_POOL'
SCOPE=r31.SCOPE
ALLOWED_DYNAMIC_FIELDS=('/hits/*/score','/dual_retrieval/scored_passages/*/score')
POOL_FIELDS={'hit_ref','case_id','source_hash','span_bytes','open_ref','origins','case_rank','score'}
ORIGIN_FIELDS={'branch','channel','rank','score','open_ref'}
OPEN_REF_FIELDS={'case_id','source_hash','passage_ids','handles','hit_spans'}

def check(value,reason):
    if not value:raise ValueError(reason)

def verified_inventory(root,files):
    root=Path(root)
    check(isinstance(files,dict),'Inventory mapping required')
    listed={}
    for path in root.rglob('*'):
        check(not path.is_symlink() and not (hasattr(path,'is_junction') and path.is_junction()) and path.resolve().is_relative_to(root),'Inventory link or escape')
        if path.is_file():
            relative=path.relative_to(root).as_posix()
            check(not any(':' in part for part in path.relative_to(root).parts),'Inventory alternate stream forbidden')
            listed[relative]=path
    check(set(listed)==set(files),'Independent inventory missing/extra paths')
    for name in files:
        check(r31.digest(listed[name])==files[name],'Independent inventory digest differs')
    return dict(files)

def scope(value):
    check(set(value)==set(SCOPE) and all(isinstance(value[k],str) and value[k] for k in SCOPE),'Invalid scope')
    return tuple(value[k] for k in SCOPE)

def diff(before,after,path=''):
    if type(before)!=type(after):return [{'path':path,'before':before,'after':after}]
    if isinstance(before,dict):
        rows=[]
        for key in sorted(set(before)|set(after)):
            if key not in before or key not in after:rows.append({'path':path+'/'+key,'before':before.get(key),'after':after.get(key),'missing':'before' if key not in before else 'after'})
            else:rows.extend(diff(before[key],after[key],path+'/'+key))
        return rows
    if isinstance(before,list):
        if len(before)!=len(after):return [{'path':path,'before':before,'after':after}]
        return [row for i,(a,b) in enumerate(zip(before,after)) for row in diff(a,b,path+'/'+str(i))]
    return [] if before==after else [{'path':path,'before':before,'after':after}]

def validate_finite_packet(value):
    if type(value) is float:check(isfinite(value),'Nonfinite capture value forbidden')
    elif isinstance(value,dict):
        for item in value.values():validate_finite_packet(item)
    elif isinstance(value,list):
        for item in value:validate_finite_packet(item)

def synthesize(packet,arm,scores,root,files):
    validate_finite_packet(packet)
    check(scope(packet['scope'])==r31.scope(arm),'Packet scope differs')
    old=packet['baseline_observation']
    check(set(old)=={'cm4_passage_review','m6_source_need','query_case','hits','dual_retrieval'},'Unexpected saved observation envelope')
    need=old['m6_source_need']
    check(old.get('cm4_passage_review') is True and old['query_case']==arm['query_case_id'] and need['source_need_id']==arm['need_id'],'Observation need/query scope differs')
    if arm['variant']=='BASELINE' and need.get('source_bound') is True:
        check(arm['query']==need.get('source_query_text') and r31.sha256(arm['query'].encode('utf-8')).hexdigest()==need.get('source_query_sha256'),'Baseline source-bound reranker query differs')
    source=need['a_sources'][0];check(source['case_id']==arm['query_case_id'],'Query source identity differs')
    raw={case:r31.bound(root,name,files).read_bytes() for case,name in packet['sources'].items()}
    check(source['case_id'] in raw and r31.sha256(raw[source['case_id']]).hexdigest()==source['source_hash'],'Query source hash differs')
    anchor=need['a_anchor'];check(source['span_bytes']==anchor['span_bytes'],'Query source span differs')
    for record in [*need['a_sources'],*need.get('a_supports',[])]:
        check(record['case_id']==source['case_id'] and record['source_hash']==source['source_hash'],'Query support identity differs')
        if 'text' in record:check(_source_text(raw[source['case_id']],record['span_bytes'])==record['text'],'Query support source bytes differ')
    check(_source_text(raw[source['case_id']],anchor['span_bytes'])==anchor['text'],'Query anchor differs')
    if need.get('source_query_contract')=='cm4-source-bound-v5':
        branches=need['retrieval_branches'];records=old['dual_retrieval']['branches']
        check(isinstance(branches,dict) and bool(branches) and set(records)==set(branches),'Captured branch keys differ')
        for name,text in branches.items():
            record=records[name]
            check(isinstance(text,str) and bool(text) and ('action_id' in record and (record['action_id']==fingerprint([arm['search_query_id'],'cm4-hybrid-branch',text]) or (record['action_id'] is None and 'provenance_path' in packet))),'Captured branch search/action binding differs')
            check(record.get('query_sha256')==r31.sha256(text.encode('utf-8')).hexdigest() and record.get('source_span_bytes')==anchor['span_bytes'],'Captured branch query/span binding differs')
            check(isinstance(record.get('request_id'),str) and bool(record['request_id']),'Missing original branch request identity')
    if any(record.get('action_id') is None for record in old['dual_retrieval']['branches'].values()):
        from .compat import null_branches
        null_branches(packet,root,files)
    union=old['dual_retrieval']['case_union']
    check(isinstance(union,list) and len(union)==len(set(union)) and old['dual_retrieval']['rerank_pool']==union[:50],'Static candidate pool order differs')
    stored=old['dual_retrieval']['scored_passages'];by_ref={row['hit_ref']:row for row in stored}
    check(len(by_ref)==len(stored)==len(arm['passages']),'Pool coverage/duplicate refs differ')
    check(all(set(row)==POOL_FIELDS for row in stored),'Unexpected scored pool row fields')
    check(all(set(row)==POOL_FIELDS|{'preview','rank'} for row in old['hits']),'Unexpected saved hit row fields')
    r31.scores_valid([row['score'] for row in stored],len(stored))
    rows=[]
    for index,(mapping,document) in enumerate(zip(arm['passages'],arm['documents'],strict=True)):
        check(mapping['document_index']==index,'Document position differs')
        check(mapping['hit_ref'] in by_ref,'Missing pool reference')
        row=deepcopy(by_ref[mapping['hit_ref']])
        check(all(row[k]==mapping[k] for k in ('case_id','case_rank','hit_ref','source_hash','span_bytes')),'Pool mapping differs')
        if 'document_index' in row:check(row['document_index']==index,'Pool document index differs')
        case=row['case_id'];check(case!=arm['query_case_id'] and row['case_rank']<=len(union) and union[row['case_rank']-1]==case,'Candidate pool rank binding differs')
        check(case in raw,'Missing candidate source')
        check(r31.sha256(raw[case]).hexdigest()==row['source_hash'] and _source_text(raw[case],row['span_bytes'])==document,'Candidate source/document differs')
        check(row.get('origins') and isinstance(row['origins'],list),'Missing static origins')
        check(all(isinstance(origin,dict) and set(origin)==ORIGIN_FIELDS for origin in row['origins']),'Unexpected static origin fields')
        for ref in [row.get('open_ref')]+[o.get('open_ref') for o in row['origins']]:
            check(isinstance(ref,dict) and set(ref)<=OPEN_REF_FIELDS and ref.get('case_id')==case and ref.get('source_hash')==row['source_hash'],'Static open reference differs')
        preview=document[:320];start=row['span_bytes'][0]
        row['preview']={'text':preview,'span_bytes':[start,start+len(preview.encode('utf-8'))],'text_sha256':r31.sha256(preview.encode('utf-8')).hexdigest()}
        rows.append(row)
    r31.scores_valid(scores,len(rows))
    for row,score in zip(rows,scores):row['score']=score
    selected=r31.select_baseline_shortlist(rows,review_limit=10)
    observation=deepcopy(old);observation['hits']=list(selected.hits)
    observation['dual_retrieval']['scored_passages']=[{k:v for k,v in row.items() if k!='preview'} for row in selected.ranked_passages]
    return ToolResult(observation,candidates=selected.candidate_case_ids)


def allowed_score_difference(row):
    pieces=row['path'].split('/')
    known=(len(pieces)==4 and pieces[1]=='hits' and pieces[2].isdigit() and pieces[3]=='score') or (len(pieces)==5 and pieces[1:3]==['dual_retrieval','scored_passages'] and pieces[3].isdigit() and pieces[4]=='score')
    return known and 'missing' not in row and all(type(row.get(k)) in (float,int) and (type(row[k]) is int or isfinite(row[k])) for k in ('before','after'))

def inspect(manifest_path,output_path,*,ledger_cache=True):
    from .compat import ledger_session,peak_rss_bytes
    import time
    cpu=time.process_time();wall=time.perf_counter()
    with ledger_session(ledger_cache) as session:
        result=_inspect(manifest_path,output_path)
        metrics=dict(session.metrics,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,peak_process_rss_bytes=peak_rss_bytes(),memory_measurement='Process RSS lifetime high-water mark, not per-inspection delta; null means unavailable')
        for name,value in [('PERFORMANCE.json',metrics),('PIN_SOURCES.json',list(session.pins.values()))]:
            with (Path(output_path)/name).open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,sort_keys=True,indent=2)
        return result


def _inspect(manifest_path,output_path):
    start=r31.digest(manifest_path);manifest=read(manifest_path)
    check(set(manifest)=={'schema','original_manifest','original_inventory','capture_inventory','captures','evaluation'},'Unknown manifest fields')
    check(manifest['schema']=='cm4-b2-pool-scored-v1','Unsupported adapter schema')
    original=manifest['original_inventory'];capture=manifest['capture_inventory']
    for inventory in (original,capture):
        check(set(inventory)=={'root','files'},'Invalid independent inventory')
        check(Path(inventory['root']).is_absolute(),'Absolute inventory root required')
        inventory['root']=Path(inventory['root']).resolve()
        check(verified_inventory(inventory['root'],inventory['files'])==inventory['files'],'Independent inventory mismatch')
    original_root=original['root'];capture_root=capture['root']
    check(not original_root.is_relative_to(capture_root) and not capture_root.is_relative_to(original_root),'Independent roots overlap')
    for inventory in (original,capture):
        check(not Path(manifest_path).resolve().is_relative_to(inventory['root']),'Adapter manifest inside source')
    check(Path(manifest['original_manifest']['path']).is_absolute(),'Absolute original manifest path required')
    original_path=Path(manifest['original_manifest']['path']).resolve()
    check(not original_path.is_relative_to(original_root) and not original_path.is_relative_to(capture_root),'Original manifest must remain external and immutable')
    original_sha=r31.digest(original_path);check(original_sha==manifest['original_manifest']['sha256'],'Original manifest digest differs')
    header=read(original_path)
    check(Path(header['source_root']).resolve()==original_root and header['files']==original['files'],'Original manifest inventory authority differs')
    saved,_,bundle,groups,results=r31.load(original_path)
    output=r31.output_new(output_path,original_root);r31.output_new(output_path,capture_root)
    evaluation_path=r31.bound(capture_root,manifest['evaluation']['path'],capture['files'])
    check(manifest['evaluation']['sha256']==capture['files'][evaluation_path.relative_to(capture_root).as_posix()],'Evaluation inventory digest differs')
    if header.get('evaluation'):
        original_evaluation=r31.bound(original_root,header['evaluation'],original['files'])
        check(manifest['evaluation']['sha256']==original['files'][original_evaluation.relative_to(original_root).as_posix()],'Independent evaluation differs from original manifest evaluation bytes')
    evaluation,_=r31.read_evaluation(evaluation_path,manifest['evaluation']['sha256'])
    check(evaluation.get('merged_complete') is True and evaluation.get('continuation_result_binding')==fingerprint(results),'Evaluation result binding differs')
    seal=fingerprint({'continuation_result_binding':fingerprint(results),'bundle':fingerprint(bundle),'receipts':{k:v['receipt'] for k,v in results.items()}})
    check(evaluation.get('results_binding')==seal,'Evaluation complete seal differs')
    expected=r31.evaluation_rows(evaluation);check(set(expected)=={s[:3] for s in groups},'Independent evaluation coverage differs')
    packets={}
    for entry in manifest['captures']:
        check(set(entry)=={'scope','packet'},'Unknown capture entry fields');key=scope(entry['scope'])
        check(key in groups and key not in packets,'Duplicate/foreign capture scope')
        packets[key]=entry['packet']
    outputs=[];comparisons=[];readiness=[]
    for key,variants in sorted(groups.items()):
        row=dict(zip(SCOPE,key));row.update(classification=CLASSIFICATION,permission_grants=[],review_ready=False,state_initialization='UNKNOWN',actual_consumer_bytes='UNKNOWN')
        try:
            check(key in packets,'Missing pool capture')
            packet=read(r31.bound(capture_root,packets[key],capture['files']))
            check(set(packet)-{'provenance_path'}=={'scope','baseline_observation','sources','query_order','session_id'},'Unknown capture packet fields')
            check(type(packet['query_order']) is int and packet['query_order']>0 and isinstance(packet['session_id'],str) and packet['session_id'],'Invalid query order/session')
            base=variants['BASELINE'];logical=logical_id(base,bundle['scorer'])
            result=synthesize(packet,base,results[logical]['receipt']['scores'],capture_root,capture['files'])
            changes=diff(packet['baseline_observation'],result.observation)
            comparisons.append(dict(zip(SCOPE,key),raw_differences=changes,allowed_dynamic_fields=list(ALLOWED_DYNAMIC_FIELDS)))
            if 'provenance_path' in packet:
                from .compat import null_branches
                comparisons[-1]['branch_provenance']=null_branches(packet,capture_root,capture['files'])
            check(all(allowed_score_difference(change) for change in changes),'Baseline non-score input drift')
            check([hit['hit_ref'] for hit in result.observation['hits']]==expected[key[:3]]['baseline_refs'],'Independent B2 baseline ordered refs differ')
            from .state import compare_consumer
            consumer=compare_consumer(packet['baseline_observation'],result.observation,packet['scope'],{case:r31.bound(capture_root,name,capture['files']).read_bytes() for case,name in packet['sources'].items()})
            comparisons[-1]['consumer']=consumer
            check(consumer['equal'],'Baseline consumer projection differs')
            baseline_status='SCORE_ONLY_DIFFERENCE' if changes else 'FIELD_EQUIVALENT'
            built=[dict(zip(SCOPE,key),variant='BASELINE',observation=result.observation,candidates=list(result.candidates),classification=CLASSIFICATION)]
            context=variants['CONTEXT'];logical=logical_id(context,bundle['scorer'])
            result=synthesize(packet,context,results[logical]['receipt']['scores'],capture_root,capture['files'])
            check([hit['hit_ref'] for hit in result.observation['hits']]==expected[key[:3]]['variant_refs'],'Independent B2 CONTEXT ordered refs differ')
            built.append(dict(zip(SCOPE,key),variant='CONTEXT',observation=result.observation,candidates=list(result.candidates),classification=CLASSIFICATION))
            outputs.extend(built);row.update(status='RECONSTRUCTED',baseline_comparison=baseline_status,query_order=packet['query_order'],session_id=packet['session_id'],origins='STATIC_CAPTURE_ONLY',open_ref_permissions='UNKNOWN')
        except (KeyError,ValueError,TypeError,HarnessError) as error:row.update(status='BLOCKED',reason=str(error),error_type=type(error).__name__)
        readiness.append(row)
    for inventory in (original,capture):check(verified_inventory(inventory['root'],inventory['files'])==inventory['files'],'Source changed during inspection')
    check(r31.digest(original_path)==original_sha and r31.digest(manifest_path)==start,'Manifest changed during inspection')
    summary={'schema':'cm4-b2-pool-scored-v1','classification':CLASSIFICATION,'status':'RECONSTRUCTED' if all(r['status']=='RECONSTRUCTED' for r in readiness) else 'INCOMPLETE','scopes':len(groups),'observations':len(outputs),'blocked_scopes':sum(r['status']=='BLOCKED' for r in readiness),'permission_grants':[],'review_ready':False,'original_manifest_sha256':original_sha,'adapter_manifest_sha256':start}
    output.mkdir(parents=True)
    for name,value in [('SUMMARY.json',summary),('OBSERVATIONS.json',outputs),('RAW_DIFF.json',comparisons),('READINESS.json',readiness)]:
        with (output/name).open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
    return summary
