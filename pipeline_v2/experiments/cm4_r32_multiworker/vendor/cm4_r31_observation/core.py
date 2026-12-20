"""Replay captured producer inputs, not runtime permissions or Review state."""
import csv,json
from copy import deepcopy
from pathlib import Path
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r31_shortlist import core as shortlist
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch,_source_text
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import QUERY_SOURCE_POLICY
SCOPE=shortlist.SCOPE
class MissingProducer(ValueError):
    def __init__(self,reason,layer=None):
        if layer is None:
            layer=next((v for token,v in [('HISTORY','history_lineage'),('FROZEN','history_lineage'),('SOURCE_BOUND','source_bound'),('POLICY','source_bound'),('GROUPED','source_bound'),('BRANCH','branch_producer'),('M3','open_ref_validator'),('OPEN_REF','open_ref_validator'),('SOURCE','source'),('PREPARED','preparation'),('BASELINE','comparison_lineage')] if token in reason),'capture')
        super().__init__(reason);self.layer=layer

def require(value,key,layer=None):
    if key not in value or value[key] is None:raise MissingProducer('MISSING_'+key.upper(),layer)
    return value[key]
def check(condition,reason):
    if not condition:raise ValueError(reason)
def scope(value):
    check(set(value)==set(SCOPE) and all(isinstance(value[k],str) and value[k].strip() for k in SCOPE),'Invalid capture scope')
    return tuple(value[k] for k in SCOPE)
def file(root,files,name):return shortlist.bound(root,name,files)
def packet_sources(packet,root,files):
    sources=require(packet,'sources');index=require(packet,'m3_index')
    if index.get('schema')!='cm4-r312-m3-v1':raise MissingProducer('MISSING_M3_VALIDATOR_VERSION')
    index=require(index,'sources');raw={}
    for case,name in sources.items():
        raw[case]=file(root,files,name).read_bytes()
        if case not in index:raise MissingProducer('MISSING_M3_SOURCE_'+case)
        check(index[case].get('source_hash')==shortlist.sha256(raw[case]).hexdigest(),'M3 source hash differs')
    return raw,index

def open_reference(lead,case,raw,index):
    ref=require(lead,'open_ref');span=require(lead,'span_bytes')
    if case not in raw or case not in index:raise MissingProducer('MISSING_SOURCE_'+case)
    digest=shortlist.sha256(raw[case]).hexdigest()
    check(lead.get('case_id',case)==case and lead.get('source_hash',ref.get('source_hash'))==digest,'Lead source differs')
    check(ref.get('case_id')==case and ref.get('source_hash')==digest,'Open ref source differs')
    _source_text(raw[case],span)
    selectors=set(ref)-{'case_id','source_hash'}
    if len(selectors)!=1 or not selectors <= {'hit_spans','passage_ids','handles'}:raise MissingProducer('MISSING_OPEN_REF_VALIDATOR')
    selector=next(iter(selectors));values=ref[selector]
    if not isinstance(values,list) or len(values)!=1:raise MissingProducer('MISSING_COMPOSITE_OPEN_REF_VALIDATOR')
    if selector=='hit_spans':
        allowed=require(index[case],'hit_spans');check(values[0] in allowed,'Open hit span absent from M3 producer')
        target=values[0]
    else:
        lookup=require(index[case],'passages' if selector=='passage_ids' else 'handles')
        check(isinstance(values[0],str) and values[0] in lookup,'Open selector absent from M3 producer');target=lookup[values[0]]
    check(target==span,'Open selector span differs from retrieved lead')

def history_lineage(packet,prefix):
    events=[json.loads(line,object_pairs_hook=shortlist.no_duplicate_keys) for line in prefix.read_text(encoding='utf-8').splitlines() if line.strip()]
    starts={};results=set();last=-1;origin=False;search=False;decision=packet['decision'];ref=packet['decision_ref']
    fields=('source_query_contract','source_hash','source_ref','paragraph_handle','proposition','a_supports','retrieval_query','requested_args','group_members','group_kind','group_query_args','query_regeneration')
    candidate_fields=('source_hash','source_ref','paragraph_handle','proposition','a_supports','retrieval_query','source_query_contract','requested_args')
    def bound(row):return {k:row[k] for k in fields if k in row}
    def assessments(value):
        if isinstance(value,dict):
            if 'proposition' in value and 'retrieval_query' in value:yield value
            for item in value.values():yield from assessments(item)
        elif isinstance(value,list):
            for item in value:yield from assessments(item)
    for event in events:
        check(isinstance(event,dict) and type(event.get('seq')) is int and event['seq']>last,'Duplicate or out-of-order prefix event')
        last=event['seq'];kind=event.get('kind')
        if kind=='frozen_survey_queries_replayed':raise MissingProducer('MISSING_FROZEN_HISTORY_VALIDATOR','history_lineage')
        if kind=='action_started':
            action_id=event['action_id'];check(action_id not in starts,'Duplicate action identity in prefix');starts[action_id]=event['action']
            if action_id==packet['session']['query_action_id']:
                check(event['action']==packet['action'],'Current query action differs from prefix');check(origin,'Search precedes accepted source decision');search=True
        elif kind=='action_result':
            action_id=event.get('action_id');check(action_id in starts and action_id not in results,'Unbound/duplicate action result');results.add(action_id)
            if event.get('status')!='success':continue
            action=starts[action_id];snapshot=(event.get('cm_context') or {}).get('source_gate',{}).get(ref)
            if snapshot is None:continue
            if snapshot.get('status')!='approved':continue
            if action.get('action') not in ('assess_source_need','assess_source_needs','revise_source_need','choose_source_span'):continue
            if snapshot.get('decision_revision',1)!=decision.get('decision_revision',1):continue
            if bound(snapshot)!=bound(decision):continue
            if any(all(candidate.get(k)==snapshot.get(k) for k in candidate_fields) for candidate in assessments(action.get('args',{}))):origin=True
    if not origin:raise MissingProducer('MISSING_SUCCESSFUL_SOURCE_DECISION_ORIGIN','history_lineage')
    if not search:raise MissingProducer('MISSING_CURRENT_QUERY_ACTION_ORIGIN','history_lineage')

def structural_query(packet,raw):
    action=require(packet,'action');decision=require(packet,'decision');decision_ref=require(packet,'decision_ref')
    check(action.get('action')=='search_corpus','Capture is not search_corpus')
    need=require(require(action,'args','source_bound'),'_m6_need','source_bound');query_case=packet['scope']['query_case_id']
    for field in ('a_anchor','a_sources','a_refs','source_gate_ref','source_need_id','source_query_contract','retrieval_policy','source_query_text','source_query_sha256','retrieval_query','retrieval_query_provenance'):require(need,field,'source_bound')
    for field in ('source_query_contract','source_hash','source_ref','paragraph_handle','proposition','retrieval_query','requested_args','status'):require(decision,field,'source_bound')
    for field in ('source_ref','paragraph_handle'):
        if not isinstance(decision[field],str) or not decision[field].strip():raise MissingProducer('MISSING_'+field.upper(),'source_bound')
    if query_case not in raw:raise MissingProducer('MISSING_QUERY_SOURCE')
    digest=shortlist.sha256(raw[query_case]).hexdigest();anchor=need['a_anchor'];supports=need.get('a_supports',[])
    require(anchor,'source_ref','source_bound')
    check(anchor['source_ref']==decision['source_ref'] and need['a_refs']==[decision['source_ref']],'Query source reference differs')
    if decision.get('source_query_contract')!=source_gate.QUERY_CONTRACT or need.get('source_query_contract')!=source_gate.QUERY_CONTRACT:raise MissingProducer('MISSING_SOURCE_BOUND_V5_VALIDATOR')
    if need.get('retrieval_policy')!=QUERY_SOURCE_POLICY:raise MissingProducer('MISSING_RETRIEVAL_POLICY_VALIDATOR')
    if 'group_query_args' in decision:raise MissingProducer('MISSING_GROUPED_QUERY_LINEAGE_VALIDATOR')
    check(need.get('source_bound') is True and need.get('source_gate_ref')==decision_ref,'Source decision reference differs')
    check(decision.get('status') in ('approved','searched') and decision.get('source_hash')==digest,'Source decision status/hash differs')
    check(decision['proposition']['span_bytes']==anchor['span_bytes'] and decision['proposition']['text']==anchor['text'],'Approved anchor differs')
    check(anchor['text']==_source_text(raw[query_case],anchor['span_bytes']),'Anchor bytes differ')
    check(supports==decision.get('a_supports',[]),'Support lineage differs')
    for record in [*need['a_sources'],*supports]:
        check(record['case_id']==query_case and record['source_hash']==digest,'Query support/source scope differs')
        if 'text' in record:check(record['text']==_source_text(raw[query_case],record['span_bytes']),'Support bytes differ')
    check(need['a_sources'][0]['case_id']==query_case,'Query case differs')
    canonical=source_gate.query_text(decision);query=decision['retrieval_query'];args=decision['requested_args'];proof=need.get('retrieval_query_provenance',{})
    if proof.get('origin')=='frozen_source_query_regeneration' or 'query_regeneration' in decision:raise MissingProducer('MISSING_FROZEN_QUERY_LINEAGE_VALIDATOR','history_lineage')
    check(args.get('decision')=='search_needed' and args.get('retrieval_query')==query,'Decision requested args differ')
    check(action['args']['text']==canonical and need.get('source_query_text')==canonical and need.get('source_query_sha256')==shortlist.sha256(canonical.encode()).hexdigest(),'Canonical retrieval query differs')
    check(need.get('retrieval_query')==query and proof.get('origin')=='survey_model_decision.retrieval_query' and proof.get('source_query_contract')==source_gate.QUERY_CONTRACT,'Retrieval query lineage differs')
    check(proof.get('decision_fingerprint')==fingerprint(decision) and proof.get('origin_args_fingerprint')==fingerprint(args) and proof.get('retrieval_query_sha256')==shortlist.sha256(query.encode()).hexdigest(),'Retrieval provenance binding differs')
    check(need.get('source_need_id')==packet['scope']['need_id']==source_gate.search_need_id(decision,digest,anchor,supports),'Source need identity differs')
    if decision.get('need_id') is not None:check(decision['need_id']==need['source_need_id'],'Decision need identity differs')
    if decision['status']=='searched':check(decision.get('need_id')==need['source_need_id'],'Searched decision lost need identity')
    branches={'source':canonical} if query==canonical else {'retrieval_query':query,'source':canonical}
    check(need.get('retrieval_branches')==branches,'Retrieval branches differ')
    return action,branches

def reject_labels(value):
    if isinstance(value,dict):
        for key,item in value.items():
            check(key.lower() not in {'gold','gold_labels','gold_paths','verdict','historical_verdict','candidate_conclusions'},'Historical verdict/gold metadata forbidden')
            reject_labels(item)
    elif isinstance(value,list):
        for item in value:reject_labels(item)

def replay_packet(packet,root,files,key,variant,arm,scores):
    reject_labels(packet)
    if packet.get('schema')!='cm4-r312-capture-v1':raise MissingProducer('MISSING_CAPTURE_VERSION')
    check(scope(require(packet,'scope'))==key and packet.get('variant')==variant,'Capture scope/variant differs')
    session=require(packet,'session');check(set(session)=={'session_id','query_action_id','history_prefix_sha256'} and all(isinstance(v,str) and v for v in session.values()),'Invalid capture session')
    check(session['query_action_id']==packet['scope']['search_query_id'],'Search query/action identity differs')
    prefix=file(root,files,require(packet,'history_prefix'));check(shortlist.digest(prefix)==session['history_prefix_sha256'],'History prefix differs')
    raw,index=packet_sources(packet,root,files);action,branches=structural_query(packet,raw)
    history_lineage(packet,prefix)
    producers=require(packet,'branch_producers')
    if producers.get('schema')!='cm4-r312-branches-v1':raise MissingProducer('MISSING_BRANCH_PRODUCER_VERSION')
    check(scope(require(producers,'scope'))==key and producers.get('session_binding')==fingerprint(session) and producers.get('action_binding')==fingerprint(action),'Branch session/action binding differs')
    records=require(producers,'branches','branch_producer')
    if not records or set(r['name'] for r in records)<set(branches):raise MissingProducer('MISSING_BRANCH_PRODUCER','branch_producer')
    check([r['name'] for r in records]==list(branches),'Branch producer order differs')
    table={}
    for record in records:
        branch_action=deepcopy(action);branch_action['args']['text']=branches[record['name']]
        check(record.get('text')==branches[record['name']] and record.get('action_binding')==fingerprint(branch_action),'Branch action/query differs')
        observation=require(record,'observation')
        if not observation.get('request_id') or not observation.get('cm4_branch_action_id'):raise MissingProducer('MISSING_BRANCH_REQUEST_LINEAGE')
        check(observation['cm4_branch_action_id']==fingerprint([session['query_action_id'],'cm4-hybrid-branch',record['text']]),'Branch action/session identity differs')
        for row in require(observation,'hits'):
            for lead in (row.get('channels') or {'representative':row}).values():open_reference(lead,row['case_id'],raw,index)
        table[fingerprint(branch_action)]=observation
    engine=DualSearch(lambda *_: (_ for _ in ()).throw(AssertionError('Reranker forbidden')))
    def branch(action):
        check(fingerprint(action) in table,'Uncaptured branch action');return ToolResult(deepcopy(table[fingerprint(action)]))
    regenerated=engine._prepare_branches(action,branch,lambda case:raw[case],branches=tuple(branches.items()),rerank_query=action['args']['text'])
    prepared=require(packet,'prepared');check(prepared==regenerated,'Full captured preparation differs from producer replay')
    check(prepared['documents']==arm['documents'],'Captured document order differs')
    check([{k:row[k] for k in ('case_id','case_rank','hit_ref','source_hash','span_bytes')} for row in prepared['passages']]==[{k:row[k] for k in ('case_id','case_rank','hit_ref','source_hash','span_bytes')} for row in arm['passages']],'Captured passage mapping differs')
    if variant=='BASELINE':check(arm['query']==prepared['query'],'Baseline reranker query differs')
    result=engine.finish(prepared,scores).observation
    supplied=packet.get('passage_session')
    if supplied is not None:
        check(set(supplied)=={'scope','session_binding','query_id','candidate_id','hit_refs','history_prefix_sha256'},'Unsupported passage session fields')
        check(scope(supplied['scope'])==key and supplied['session_binding']==fingerprint(session) and supplied['query_id']==session['query_action_id'] and supplied['history_prefix_sha256']==session['history_prefix_sha256'],'Stale passage session')
        refs={h['hit_ref'] for h in result['hits'] if h['case_id']==supplied['candidate_id']}
        check(bool(refs) and isinstance(supplied['hit_refs'],list) and bool(supplied['hit_refs']) and set(supplied['hit_refs'])<=refs,'Passage session refs outside selected candidate')
    return result,{'session':session,'action':action,'prepared':prepared}

def inspect(manifest_path,output_path):
    start=shortlist.digest(manifest_path);manifest=read(manifest_path)
    check(set(manifest)=={'schema','source_root','files','shortlist_manifest','captures'},'Unknown or missing manifest fields')
    root=Path(manifest['source_root']).resolve();files=manifest['files']
    check(manifest.get('schema')=='cm4-r312-v1','Unknown inspection manifest')
    check(not Path(manifest_path).resolve().is_relative_to(root),'Manifest must be outside source')
    check(shortlist.inventory(root)==files,'Source inventory differs');output=shortlist.output_new(output_path,root)
    r31_path=file(root,files,manifest['shortlist_manifest'])
    nested=read(r31_path);nested_root=Path(nested['source_root']).resolve()
    check(nested_root.is_relative_to(root),'R31 source root is outside observation source')
    r31,r31_root,bundle,groups,results=shortlist.load(r31_path)
    captures={}
    for entry in manifest.get('captures',[]):
        key=(scope(entry['scope']),entry['variant']);check(key not in captures and entry['variant'] in ('BASELINE','CONTEXT'),'Duplicate/unknown capture')
        check(key[0] in groups,'Foreign capture scope');captures[key]=entry['packet']
    observations=[];missing=[];baseline={};validations=[]
    for variant in ('BASELINE','CONTEXT'):
        for key,variants in sorted(groups.items()):
            arm=variants[variant];logical=logical_id(arm,bundle['scorer']);scores=results[logical]['receipt']['scores']
            hits=shortlist.select_baseline_shortlist([dict(p,score=s) for p,s in zip(arm['passages'],scores,strict=True)],review_limit=10).hits
            try:
                if variant=='CONTEXT' and key not in baseline:raise MissingProducer('BASELINE_NOT_RECONSTRUCTED')
                if (key,variant) not in captures:raise MissingProducer('MISSING_CAPTURE')
                packet=read(file(root,files,captures[key,variant]));observation,lineage=replay_packet(packet,root,files,key,variant,arm,scores)
                if variant=='BASELINE':baseline[key]=lineage
                else:check(lineage==baseline[key],'Divergent BASELINE/CONTEXT history or retrieval inputs')
                observations.append(dict(zip(SCOPE,key),variant=variant,observation=observation,classification='REPLAYED_CAPTURED_INPUTS_ONLY'))
                validations.append(dict(zip(SCOPE,key),variant=variant,status='REPLAYED_CAPTURED_INPUTS_ONLY',stopped_layer=None,last_verified_layer='observation'))
            except MissingProducer as error:
                validations.append(dict(zip(SCOPE,key),variant=variant,status='INCOMPLETE',stopped_layer=error.layer,reason=str(error)))
                for hit in hits or [None]:missing.append(dict(zip(SCOPE,key),variant=variant,hit_ref=hit['hit_ref'] if hit else '',candidate_case_id=hit['case_id'] if hit else '',source_hash=hit['source_hash'] if hit else '',span_bytes=json.dumps(hit['span_bytes']) if hit else '',layer=error.layer,reason=str(error)))
    check(shortlist.inventory(root)==files and shortlist.digest(manifest_path)==start,'Input changed during inspection')
    summary={'status':'CAPTURED_INPUTS_REPLAYED' if len(observations)==2*len(groups) else 'INCOMPLETE','observations_built':len(observations),'expected_observations':2*len(groups),'missing_rows':len(missing),'classification':'REPLAYED_CAPTURED_INPUTS_ONLY','permission_grants':[],'review_ready':False,'manifest_sha256':start,'input_inventory_binding':fingerprint(files)}
    layers={'observation':{'status':summary['status']},'producer_stage':{'capture':'AFTER_RETRIEVAL_ACTIONS','observation_construction':'BEFORE_REVIEW_INFERENCE'},'embedding_budget':{'status':'UNKNOWN','reason':'No embedding tokenizer/Engine authorization executed'},'read_permissions':{'status':'UNKNOWN','grants':[]},'fitted_bytes':{'status':'UNKNOWN'},'review_receipt':{'status':'UNKNOWN','reason':'Only occurs after a real Review request; never manufactured'},'pre_review_state':{'status':'UNKNOWN'},'passage_session':{'status':'UNKNOWN','reason':'Created only by passage_review.execute; supplied export only checked for scope consistency'},'reuse_verdict':False,'review_ready':False}
    layers['validations']=validations
    output.mkdir(parents=True)
    for name,value in [('SUMMARY.json',summary),('LAYER_MATRIX.json',layers),('OBSERVATIONS.json',observations)]:
        with (output/name).open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
    with (output/'MISSING.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=[*SCOPE,'variant','hit_ref','candidate_case_id','source_hash','span_bytes','layer','reason'],lineterminator='\n');writer.writeheader();writer.writerows(missing)
    return summary
