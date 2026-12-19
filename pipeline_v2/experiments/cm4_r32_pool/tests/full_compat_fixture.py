"""Main's complete synthetic compatibility capture; never operational data."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import json,sys,tempfile
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_r32_pool import compat,core,state
from pipeline_v2.experiments.cm4_r32_pool.tests.compat_fixture import create_native,build_source_mapping
from pipeline_v2.experiments.cm4_r32_pool.tests.test_state_probe import with_state_prefix
from pipeline_v2.experiments.cm4_modal_runtime.compute.core import action_binding
from pipeline_v2.experiments.context_manager_v2 import source_gate,survey_policy
from pipeline_v2.agent_harness.contracts import fingerprint

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def dump(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def ref(root,name):return {'path':name,'sha256':core.r31.digest(root/name)}
def create(root,mode='compute-cache-null-v1',recovery=True):
    root=Path(root);adapter,request,parent=create_native(root)
    _,base,scope,sources=with_state_prefix(adapter)
    outer=read(adapter);capture=Path(outer['capture_inventory']['root']);packet=read(capture/'packet.json')
    observation=packet['baseline_observation'];need=observation['m6_source_need']
    for record in observation['dual_retrieval']['branches'].values():record['action_id']=None
    closure_id='synthetic-closed-survey';need['survey_closure_id']=closure_id
    events=[json.loads(line) for line in base.decode('utf-8').splitlines()];context=events[-1]['cm_context']
    decision=context['source_gate'][need['source_gate_ref']];query=source_gate.query_text(decision)
    entry={'decision':deepcopy(decision),'decision_fingerprint':survey_policy.decision_identity(decision),'query_text':query,'query_sha256':sha256(query.encode()).hexdigest()}
    context['survey']={'policy':survey_policy.POLICY,'phase':'retrieval','closures':[{'closure_id':closure_id,'permits':{need['source_gate_ref']:entry}}],'completion':closure_id,'consumed':{},'fixture_preserved':'Survey planning'}
    run_path,plan_path,run,plan,case,run_name,relative,percase=build_source_mapping(capture/'source',scope,sha256(sources[scope['query_case_id']]).hexdigest())
    producer_names=['pipeline_v2/experiments/context_manager_v2/dual_search.py','pipeline_v2/experiments/cm4_modal_runtime/cloud_wave.py','pipeline_v2/experiments/cm4_modal_runtime/compute/cache.py','pipeline_v2/experiments/cm4_modal_runtime/compute/core.py']
    pins={};code_refs={}
    for i,name in enumerate(producer_names):
        target='producer-'+str(i)+'.py';(capture/target).write_bytes((ROOT/name).read_bytes());pins[name]=core.r31.digest(capture/target);code_refs[name]=ref(capture,target)
    plan['manifest']={'code':pins}
    if recovery:
        history={'response_schema_recovery':{'fixture':'hash-object-enabled-without-recovery-event'}}
        plan.update(history_source=history,fresh=False,inherited_state=True);run['schema_recovery']=history
    dump(plan_path,plan);dump(run_path,run)
    events[0]['config']['identity']['run_id']=percase
    events[0]['config']['cm23']={'code':pins,'run_binding':{'local_plan':deepcopy(plan)}}
    def admitted(req):return {'kind':'request_admitted','request_id':req,'retry_of':None,'consumed_refs':[],'remaining_excerpts':[],'excerpts':[],'current_payload_source_refs':[],'payload':'synthetic request'}
    def received(req):return {'kind':'request_result','request_id':req,'status':'success','received_response':True,'schema_validation':'passed','telemetry_error':None}
    def started(req,action):return {'kind':'action_started','request_id':req,'action_id':fingerprint([req,'action']),'action':action,'action_fingerprint':fingerprint(action),'executes_tool':False}
    def returned(action_id,result,ctx):return {'kind':'action_result','action_id':action_id,'status':'success','result':result,'reason':None,'reload_refs':[],'invalidated_assessments':[],'assessments':[],'pending_assessments':[],'final':None,'local_elapsed_ms':0,'cm_context':deepcopy(ctx)}
    close_request='synthetic-complete-survey';close_action={'action':'complete_source_survey','args':{'reason':'All original source decisions captured.'}}
    events.extend([admitted(close_request),received(close_request),started(close_request,close_action),returned(fingerprint([close_request,'action']),None,context)])
    action={'action':'search_corpus','args':{'text':query,'channel':'hybrid','limit':50,'_m6_need':deepcopy(need)}}
    result={'observation':deepcopy(observation),'candidates':list(dict.fromkeys(h['case_id'] for h in observation['hits'])),'source_requests':[],'source_hashes':{},'excerpts':[]}
    events.extend([admitted(request),received(request),started(request,action),returned(parent,result,context)])
    for i,event in enumerate(events,1):event['seq']=i
    (capture/'history.jsonl').write_bytes(''.join(json.dumps(e,ensure_ascii=False)+'\r\n' for e in events).encode('utf-8'))
    mapping={'campaign_id':scope['run_id'],'query_case_id':scope['query_case_id'],'ledger_run_id':percase,'per_case_id':percase,'query_source_hash':sha256(sources[scope['query_case_id']]).hexdigest(),'ledger_sha256':core.r31.digest(capture/'history.jsonl'),'continuation_lineage':{'local_plan':deepcopy(plan)}}
    projection={'campaign_id':scope['run_id'],'source_run_name':run_name,'case_run_relative':relative,'source_case_record':case,'cases':[mapping]};dump(capture/'mapping.json',projection)
    proof={'schema':'cm4-b2-history-provenance-v1','format':mode,'scope':scope,'ledger':ref(capture,'history.jsonl'),'producer':code_refs[producer_names[0]],'campaign_manifest':ref(capture,'mapping.json'),'mapping':mapping,'source_run':ref(capture,'source/RUN.json'),'source_case_plan':ref(capture,'source/PLAN.json')}
    if mode=='compute-cache-null-v1':
        binding={'version':'cm4-gpu-wave-v1','closure_id':closure_id,'decision_fingerprint':entry['decision_fingerprint'],'action':action_binding(action),'pins':{'code':pins},'retrieval_policy':need['retrieval_policy'],'retrieval_branches':deepcopy(need['retrieval_branches']),'branch_inputs':{name:{'query':text,'query_sha256':sha256(text.encode()).hexdigest(),'input_tokens':8} for name,text in need['retrieval_branches'].items()}}
        item={'item_id':fingerprint(binding),'source_need_ref':need['source_gate_ref'],'decision_fingerprint':entry['decision_fingerprint'],'query':query,'input_tokens':8,'action':action,'binding':binding,'branches':binding['branch_inputs']}
        wave={'version':'cm4-gpu-wave-v1','query_case':scope['query_case_id'],'source_hash':mapping['query_source_hash'],'closure_id':closure_id,'bindings':{'code':pins},'retrieval_policy':need['retrieval_policy'],'items':[item],'blocked_items':[],'semantic_mutations':0}
        cached={'item_id':item['item_id'],'plan_sha256':fingerprint(wave),'binding':binding,'observation':deepcopy(observation),'candidates':result['candidates']}
        dump(capture/'wave.json',wave);dump(capture/'cached.json',cached)
        proof.update(wave_plan=ref(capture,'wave.json'),cache_result=ref(capture,'cached.json'),code_producers={name:code_refs[name] for name in producer_names[1:]},hybrids={})
        for i,(name,text) in enumerate(need['retrieval_branches'].items()):
            filename='hybrid-'+str(i)+'.json';sealname='hybrid-'+str(i)+'.binding.json'
            hybrid={'request_id':observation['dual_retrieval']['branches'][name]['request_id'],'query_case':scope['query_case_id'],'query_sha256':sha256(text.encode()).hexdigest()}
            dump(capture/filename,hybrid)
            seal={'identity':{'policy':need['retrieval_policy'],'plan_sha256':fingerprint(wave),'parent_item_id':item['item_id'],'branch_name':name,'query':text,'stage':'hybrid.json','parent_binding':binding},'content_sha256':core.r31.digest(capture/filename)}
            dump(capture/sealname,seal);proof['hybrids'][name]={'result':ref(capture,filename),'binding':ref(capture,sealname)}
    else:
        journal=[]
        for name,text in need['retrieval_branches'].items():
            branch_id=fingerprint([parent,'cm4-hybrid-branch',text]);common={'operation':fingerprint([branch_id,text,scope['query_case_id'],50]),'action_id':branch_id,'query_case':scope['query_case_id'],'query_sha256':sha256(text.encode()).hexdigest(),'limit':50}
            journal.extend([{'kind':'search_admitted',**common},{'kind':'search_returned',**common,'status':'success','m3_request_id':observation['dual_retrieval']['branches'][name]['request_id']}])
        dump(capture/'journal.json',journal);proof['branch_journal']=ref(capture,'journal.json')
    dump(capture/'proof.json',proof);packet['provenance_path']='proof.json';dump(capture/'packet.json',packet)
    outer['capture_inventory']['files']=core.r31.inventory(capture);dump(adapter,outer)
    selector={'schema':'cm4-b2-pool-state-probe-v2','adapter_manifest_sha256':core.r31.digest(adapter),'prefixes':[{'scope':scope,'provenance_path':'proof.json'}]};dump(adapter.parent/'state-v2.json',selector)
    return adapter,adapter.parent/'state-v2.json',proof,events,sources

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='r32a1-main-') as temp:
        root=Path(temp);adapter,selector,proof,events,sources=create(root)
        print(core.inspect(adapter,root/'static'))
        assert state.main(['--manifest',str(adapter),'--state-manifest',str(selector),'--output',str(root/'state')])==0
        report=read(root/'state/STATE_READINESS.json');print(report)
        assert all('branches' in row for row in report['rows'])
        row=report['rows'][0];a=row['branches']['BASELINE'];b=row['branches']['CONTEXT']
        assert a['initial_state_binding']==b['initial_state_binding']
        assert a['initial_recovery']['suffix_digest']==b['initial_recovery']['suffix_digest']
        print('PASS full cache null static +state-v2 request boundary +actual recovery HASH replay; no DB/provider')
