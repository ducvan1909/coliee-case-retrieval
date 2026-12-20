"""Read-only prefix checks and isolated in-memory host probes, never run admission."""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from types import SimpleNamespace
import argparse,json,tempfile
from pathlib import Path
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import fingerprint,HarnessError
from pipeline_v2.agent_harness.evidence import normalize_result
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.context_manager_v2 import passage_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import default_context
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r31_observation import core as strict

PROFILE='SIMULATED_HOST_LEGACY_VISIBILITY_COMPATIBILITY'
SCOPE=r31.SCOPE

def check(value,reason):
    if not value:raise ValueError(reason)

def query_from_observation(scope,observation):
    """Project a newly synthesized ToolResult, without manufacturing ledger receipts."""
    return {'query_id':scope['search_query_id'],'action_id':scope['search_query_id'],
        'need_id':scope['need_id'],'issue':observation['m6_source_need']['source_query_text'],
        'source_need':deepcopy(observation['m6_source_need']),
        'candidate_ids':list(dict.fromkeys(hit['case_id'] for hit in observation['hits'])),
        'hits':deepcopy(observation['hits']),'survey_exposed':[],'raw_exposed':[],
        'passage_review':True,'conclusion':None}

class MemoryHost:
    """Actual host functions with a bounded fixture frame; no provider or DB handle."""
    _branch=staticmethod(Engine._branch)
    _payload_base=Engine._payload_base
    _survey_preview=Engine._survey_preview
    _transition_result=Engine._transition_result
    _progress=staticmethod(Engine._progress)
    _sync_missing=staticmethod(Engine._sync_missing)
    gate_enabled=True
    page_size=5
    identity_check_enabled=True
    survey_first=True
    decision_contract='citation_v1'
    citation_prompt_version='citation_v1'
    evidence_continuity_policy='legacy_v1'
    query_source_context_policy='legacy'
    action_contract_enabled=False
    def __init__(self,scope,sources,state,events):
        self.scope=scope;self.sources=sources;self.state=state;self.events=events
        self._survey_previews={}
        self.store=SimpleNamespace(raw_reader=lambda case:self.sources[case])
        self.harness=SimpleNamespace(identity=SimpleNamespace(query_id=scope['query_case_id'],
            query_source_hash=sha256(sources[scope['query_case_id']]).hexdigest()),
            budget=SimpleNamespace(max_output_tokens=512),_write=self.write)
    def _events(self):return self.events
    def _feedback(self,context):
        return {'last_action':{'action_id':self.scope['search_query_id'],
            'action':'search_corpus','status':'success','reason':None}}
    def write(self,db,state,kind,**fields):
        check(db is None,'Memory probe cannot use a database')
        event={'seq':max((e['seq'] for e in self.events),default=0)+1,'kind':kind,**deepcopy(fields)}
        self.events.append(event);state.apply(event)

def consumer_projection(observation,scope,sources):
    """Bounded compile_view probe only; actual admission/fit/visibility stays unknown."""
    state=RunState();context=default_context();query=query_from_observation(scope,observation)
    result=ToolResult(deepcopy(observation),candidates=tuple(query['candidate_ids']))
    state.add_result(normalize_result(result,state,search=True))
    host=MemoryHost(scope,sources,state,[])
    return passage_review.compile_view(host,state,context,query,2048)

def compare_consumer(before,after,scope,sources):
    left=consumer_projection(before,scope,sources);right=consumer_projection(after,scope,sources)
    return {'equal':left==right,'status':'SIMULATED_COMPILE_EQUIVALENT' if left==right else 'SIMULATED_COMPILE_DIFFERENT',
        'profile':PROFILE,'before_binding':fingerprint(left),'after_binding':fingerprint(right),
        'actual_post_fit_bytes':'UNKNOWN','modern_visibility_receipt':'UNKNOWN'}

@dataclass
class Branch:
    state:RunState
    context:dict
    events:list
    query:dict
    host:MemoryHost
    initial_binding:str | None = None
    initial_recovery:dict | None = None

def _source_records(state,sources):
    for case,digest in state.source_hashes.items():
        check(case in sources and sha256(sources[case]).hexdigest()==digest,'Initial source hash differs or source missing')
    for record in [*state.catalog.values(),*state.current_records.values()]:
        raw=sources[record['case_id']]
        check(sha256(raw).hexdigest()==record['source_hash'],'Existing evidence source hash differs')
        text=strict._source_text(raw,record['span_bytes'])
        check(text==record['text'] and sha256(text.encode('utf-8')).hexdigest()==record['text_sha256'],'Existing evidence bytes differ')
    check(set(state.delivered)<=set(state.catalog),'Delivered reference is outside the initial catalog')

def _decision_origin(events,decision_ref,decision):
    fields=('source_query_contract','source_hash','source_ref','paragraph_handle','proposition','a_supports','retrieval_query','requested_args','group_members','group_kind','group_query_args','query_regeneration')
    selected=lambda value:{k:value[k] for k in fields if k in value}
    candidate_fields=('source_query_contract','source_hash','source_ref','paragraph_handle','proposition','a_supports','retrieval_query','requested_args')
    def candidates(value):
        if isinstance(value,dict):
            if 'proposition' in value and 'retrieval_query' in value:yield value
            for child in value.values():yield from candidates(child)
        elif isinstance(value,list):
            for child in value:yield from candidates(child)
    starts={};done=set();origin=False
    for event in events:
        if event['kind']=='action_started':
            check(event['action_id'] not in starts,'Duplicate original action')
            starts[event['action_id']]=event['action']
        if event['kind']=='action_result':
            action_id=event['action_id'];check(action_id in starts and action_id not in done,'Unbound or duplicate original action result');done.add(action_id)
            if event.get('status')!='success':continue
            action=starts[action_id];snapshot=(event.get('cm_context') or {}).get('source_gate',{}).get(decision_ref)
            if action.get('action') not in ('assess_source_need','assess_source_needs','revise_source_need','choose_source_span') or not snapshot:continue
            if snapshot.get('status')=='approved' and selected(snapshot)==selected(decision) and snapshot.get('decision_revision',1)==decision.get('decision_revision',1):
                origin=origin or any(all(row.get(k)==snapshot.get(k) for k in candidate_fields) for row in candidates(action.get('args',{})))
    check(origin,'Approved source decision has no matching successful origin')

def initial_state_binding(state):
    def project(value):
        if isinstance(value,dict):return {'mapping':sorted([[repr(k),project(v)] for k,v in value.items()],key=lambda row:row[0])}
        if isinstance(value,(list,tuple)):return [project(v) for v in value]
        if isinstance(value,set):return {'set':sorted(repr(v) for v in value)}
        if hasattr(value,'copy') and hasattr(value,'hexdigest'):return {'hash_digest':value.copy().hexdigest()}
        return value
    return fingerprint(project(vars(state)))


def fork_states(prefix_bytes,expected_sha256,scope,observations,sources,mapping=None):
    """Preserve the full valid common prefix; reject later state instead of clearing it."""
    check(sha256(prefix_bytes).hexdigest()==expected_sha256,'State prefix digest differs')
    check(set(observations)=={'BASELINE','CONTEXT'},'Both reconstructed variants required')
    events=[json.loads(line,object_pairs_hook=r31.no_duplicate_keys) for line in prefix_bytes.decode('utf-8').splitlines() if line.strip()]
    check(bool(events) and events[0]['kind']=='run_created','Full run prefix required')
    check(all(type(e.get('seq')) is int for e in events) and all(a['seq']<b['seq'] for a,b in zip(events,events[1:])),'State prefix sequence differs')
    forbidden={'search_corpus','search_identity',*passage_review.ACTIONS,'read_case_passages','read_query_citation_context','request_identity_check','conclude_search_query'}
    check(not any(e.get('action',{}).get('action') in forbidden for e in events if e['kind']=='action_started'),'Prefix is after first search or Review; static input only')
    state=RunState(deepcopy(events));identity=state.config['identity']
    check(identity['run_id']==(mapping['ledger_run_id'] if mapping else scope['run_id']) and identity['query_id']==scope['query_case_id'],'Initial state run/query scope differs')
    check(state.in_flight is None and state.pending_action is None and state.active_action is None,'Initial prefix has unfinished request or action')
    contexts=[e['cm_context'] for e in events if isinstance(e.get('cm_context'),dict)]
    check(bool(contexts),'Initial Survey context missing');context=deepcopy(contexts[-1])
    check(not any(context.get(k) for k in ('passage_session','passage_positions','candidate_conclusions','query_conclusions')),'Initial prefix contains Review state')
    _source_records(state,sources)
    before=fingerprint(context)
    for observation in observations.values():
        need=observation['m6_source_need'];ref=need['source_gate_ref'];decision=context['source_gate'][ref]
        check(decision.get('status')=='approved','Source gate is not approved at the common prefix')
        packet={'scope':scope,'action':{'action':'search_corpus','args':{'text':need['source_query_text'],'_m6_need':need}},'decision':decision,'decision_ref':ref}
        strict.structural_query(packet,sources);_decision_origin(events,ref,decision)
        check(observation['query_case']==scope['query_case_id'],'Observation scope differs from prefix')
        check(need['source_need_id']==scope['need_id'],'Observation need differs from prefix')
        for hit in observation['hits']:
            case=hit['case_id'];raw=sources[case]
            check(sha256(raw).hexdigest()==hit['source_hash'],'Observation candidate source hash differs')
            check(hit['hit_ref']==fingerprint([case,hit['source_hash'],hit['span_bytes']]),'Observation hit reference differs')
            text=strict._source_text(raw,hit['span_bytes']);preview=text[:320];left=hit['span_bytes'][0]
            check(hit['preview']=={'text':preview,'span_bytes':[left,left+len(preview.encode('utf-8'))],'text_sha256':sha256(preview.encode('utf-8')).hexdigest()},'Observation preview binding differs')
    check(observations['BASELINE']['m6_source_need']==observations['CONTEXT']['m6_source_need'],'Variants have divergent source need histories')
    result={}
    for variant,observation in observations.items():
        branch_events=deepcopy(events);branch_state=RunState(branch_events);branch_context=deepcopy(context)
        check(initial_state_binding(branch_state)==initial_state_binding(state),'Independent initial RunState replay differs')
        query=query_from_observation(scope,observation)
        branch_state.add_result(normalize_result(ToolResult(deepcopy(observation),candidates=tuple(query['candidate_ids'])),branch_state,search=True))
        host=MemoryHost(scope,deepcopy(sources),branch_state,branch_events)
        # The real host transition consumes only this branch's current Survey permit.
        # It establishes results state; no original event or provider receipt is invented.
        host._transition_result(branch_context,{'action':'search_corpus','args':{'text':query['issue'],'_m6_need':query['source_need']}},
            {'status':'success','action_id':scope['search_query_id'],'result':{'observation':observation}})
        result[variant]=Branch(branch_state,branch_context,branch_events,query,host,initial_state_binding(state),{'suffix_count':state._response_recovery_suffix_count,'suffix_digest':state._response_recovery_suffix.copy().hexdigest() if state._response_recovery_suffix is not None else None})
    check(fingerprint(context)==before,'Initial context mutated')
    return result

def open_session(branch,candidate_ref):
    """Use the host's actual session transition, scoped to the freshly compiled menu."""
    compiled=passage_review.compile_view(branch.host,branch.state,branch.context,branch.query,2048)
    target=compiled[2].get(candidate_ref)
    check(target and target.get('kind')=='candidate' and target['case_id'] in branch.query['candidate_ids'],'Candidate ref is outside this session menu')
    check(not branch.context.get('passage_session'),'Session already active')
    manifest={'handles':compiled[2]}
    passage_review.execute(branch.host,None,branch.state,branch.context,branch.query,
        {'action':'open_candidate_passages','args':{'candidate_ref':candidate_ref}},manifest,
        fingerprint(['offline-host-probe',branch.query['query_id'],candidate_ref]))
    return deepcopy(branch.context['passage_session'])

def probe_pair(prefix_bytes,expected_sha256,scope,observations,sources,mapping=None):
    branches=fork_states(prefix_bytes,expected_sha256,scope,observations,sources,mapping)
    report={}
    for variant,branch in branches.items():
        before=deepcopy(branch.state.catalog);delivered=deepcopy(branch.state.delivered);receipts=deepcopy(branch.state.receipts)
        original_survey=deepcopy(branch.context.get('survey'));source_gate=deepcopy(branch.context['source_gate'])
        compiled=passage_review.compile_view(branch.host,branch.state,branch.context,branch.query,2048)
        refs=[ref for ref,target in compiled[2].items() if target.get('kind')=='candidate']
        check(bool(refs),'No candidate available to initialize a session')
        session=open_session(branch,refs[0])
        check(branch.state.catalog==before and branch.state.delivered==delivered and branch.state.receipts==receipts,'Host probe changed prior evidence/receipts')
        check(branch.context.get('survey')==original_survey and branch.context['source_gate']==source_gate,'Host probe changed Survey or source gate')
        report[variant]={'initial_state_binding':branch.initial_binding,'initial_recovery':branch.initial_recovery,'status':'SIMULATED_HOST_SESSION_CREATED','candidate_id':session['candidate_id'],
            'initial_evidence_preserved':True,'survey_preserved':True,'receipts_created':0,'permission_grants':[]}
    check(branches['BASELINE'].context is not branches['CONTEXT'].context and branches['BASELINE'].state is not branches['CONTEXT'].state,'Branch state aliases')
    return {'classification':'SIMULATED','profile':PROFILE,'branches':report,'independent_initial_state':'SIMULATED',
        'modern_visibility_receipt':'UNKNOWN','actual_read_permissions':'UNKNOWN','actual_post_fit_bytes':'UNKNOWN','review_ready':False,'permission_grants':[]}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True,help='Adapter manifest already accepted by the pool inspector')
    parser.add_argument('--state-manifest',required=True,help='External read-only prefix selector manifest')
    parser.add_argument('--output',required=True)
    args=parser.parse_args(argv)
    try:
        from . import core
        probe_sha=r31.digest(args.state_manifest);adapter_sha=r31.digest(args.manifest)
        adapter=core.read(args.manifest);probe=core.read(args.state_manifest)
        check(set(probe)=={'schema','adapter_manifest_sha256','prefixes'} and probe['schema'] in ('cm4-b2-pool-state-probe-v1','cm4-b2-pool-state-probe-v2'),'Invalid state probe manifest')
        check(probe['adapter_manifest_sha256']==adapter_sha,'State/adapter manifest binding differs')
        original=Path(adapter['original_inventory']['root']).resolve();capture=Path(adapter['capture_inventory']['root']).resolve();files=adapter['capture_inventory']['files']
        output=r31.output_new(args.output,original);r31.output_new(args.output,capture)
        with tempfile.TemporaryDirectory(prefix='cm4-r32-state-') as tmp:
            core.inspect(args.manifest,Path(tmp)/'inspection')
            observations=core.read(Path(tmp)/'inspection/OBSERVATIONS.json')
        packets={core.scope(e['scope']):core.read(r31.bound(capture,e['packet'],files)) for e in adapter['captures']}
        seen=set();rows=[]
        for entry in probe['prefixes']:
            check(set(entry)==({'scope','provenance_path'} if probe['schema'].endswith('v2') else {'scope','path','sha256'}),'Unknown state prefix selector fields');key=core.scope(entry['scope'])
            check(key not in seen and key in packets,'Duplicate/foreign state prefix scope');seen.add(key)
            row={'scope':entry['scope'],'review_ready':False,'permission_grants':[]}
            try:
                packet=packets[key];check(packet['query_order']==1,'Only first search supports independent prefix initialization')
                bound={r['variant']:r['observation'] for r in observations if tuple(r[k] for k in SCOPE)==key}
                check(set(bound)=={'BASELINE','CONTEXT'},'Static adapter did not reconstruct both variants')
                source={case:r31.bound(capture,name,files).read_bytes() for case,name in packet['sources'].items()}
                if probe['schema'].endswith('v2'):
                    from .compat import boundary,load,search_link
                    if 'provenance_path' in packet:check(packet['provenance_path']==entry['provenance_path'],'State/static provenance selectors differ')
                    proof,history,_=load(capture,files,entry['provenance_path'],entry['scope'])
                    _,_,returned=search_link(history,entry['scope'])
                    check(returned['result']['observation']==packet['baseline_observation'],'State/static original observation differs')
                    prefix,mapping,boundary_info=boundary(capture,files,entry['provenance_path'],entry['scope'])
                    row['boundary']=boundary_info;row['identity_mapping']=mapping
                    row.update(probe_pair(prefix,sha256(prefix).hexdigest(),entry['scope'],bound,source,mapping))
                else:
                    prefix=r31.bound(capture,entry['path'],files).read_bytes()
                    row['boundary']={'classification':'OBSERVED_PREFIX_ONLY'}
                    row.update(probe_pair(prefix,entry['sha256'],entry['scope'],bound,source))
            except (ValueError,KeyError,TypeError,HarnessError) as error:row.update(status='UNKNOWN',reason=str(error),error_type=type(error).__name__)
            rows.append(row)
        core.verified_inventory(original,adapter['original_inventory']['files']);core.verified_inventory(capture,files)
        check(adapter_sha==r31.digest(args.manifest),'Adapter changed during state probe')
        check(r31.digest(adapter['original_manifest']['path'])==adapter['original_manifest']['sha256'],'Original manifest changed during state probe')
        check(r31.digest(args.state_manifest)==probe_sha,'State selector changed during inspection')
        output.mkdir(parents=True)
        (output/'STATE_READINESS.json').write_text(json.dumps({'schema':'cm4-b2-pool-state-probe-v1','rows':rows,'review_ready':False,'permission_grants':[]},ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        print(json.dumps({'status':'DIAGNOSTIC_ONLY','scopes':len(rows),'review_ready':False,'permission_grants':[]}));return 0
    except Exception as error:
        print(json.dumps({'status':'INVALID','reason':str(error),'review_ready':False,'permission_grants':[]}));return 2

if __name__=='__main__':raise SystemExit(main())
