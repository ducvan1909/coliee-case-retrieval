"""Deterministic controlled inputs and ordinary Engine transition recipes (P1.2a)."""
from hashlib import sha256
from pathlib import Path
import random

from .replay import ReplayError

FIXED_POLICY={'pool_limit':50,'review_limit':50,'search_limit':50,'input_cap':8500,'output_cap':1024,'page_size':5}
DEFAULT_CONTROLS={'seed':1729,'phase':'review','lifecycle':'steady','history_family':'stable_state','event_target':50,
                  'candidate_count':5,'evidence':'medium','source_bytes':12000,'query_bytes':400,'lead_bytes':400,
                  'density':'normal','fullness_target':None}
EVIDENCE_BYTES={'small':3000,'medium':12000,'large':48000}

class UnsupportedPoint(ReplayError):
    def __init__(self, message, partial=None):
        super().__init__(message)
        self.partial = partial or {}

def _text(seed,byte_target,density='normal'):
    rng=random.Random(seed)
    vocabulary=('notice','fairness','court','reason','authority','appeal','context','evidence') if density=='normal' else ('a','b','c','d')
    words=[];size=0
    while size<byte_target:
        word=rng.choice(vocabulary);words.append(word);size+=len(word)+1
    return ' '.join(words)[:byte_target]

def make_tools(controls):
    from pipeline_v2.agent_harness import SourceExcerpt,ToolResult
    from pipeline_v2.agent_harness.contracts import fingerprint
    def excerpt(case,text):
        raw=text.encode();digest=sha256(raw).hexdigest()
        return SourceExcerpt(case,digest,(0,len(raw)),text,digest)
    query='The Court applied the notice fairness rule in this dispute. '
    query+=_text(controls['seed'],max(0,controls['query_bytes']-len(query)),controls['density'])
    class ControlledTools:
        def __init__(self):
            self.controls=controls
            self.query_case=excerpt('query-case',query)
            self.candidate_cases={}
            for index in range(controls['candidate_count']):
                name='candidate-'+str(index).zfill(3)
                header='Candidate case '+str(index)+' identity header. '
                body=header+_text(controls['seed']+100+index,max(100,controls['source_bytes']-len(header)),controls['density'])
                self.candidate_cases[name]=excerpt(name,body)
            self.rows={self.query_case.case_id:self.query_case,**self.candidate_cases}
            self.query_paragraphs=({'handle':'p000001','span_bytes':self.query_case.span_bytes},)
            self.fingerprint=fingerprint(['p12-controlled-mock-tools-v1',{key:row.source_hash for key,row in self.rows.items()}])
        def query_start(self):return ToolResult({'kind':'query_map','items':[]},(self.query_case,)),self.query_case
        def verify_source(self,case,digest):return case in self.rows and self.rows[case].source_hash==digest
        def open_source(self,args):
            row=self.rows[args['case_id']];return ToolResult({'case_id':row.case_id},(row,),(row.case_id,))
        def expand_source(self,args):return self.open_source(args)
        def open_query(self,args):return ToolResult({},(self.query_case,))
        def search_corpus(self,args):raise AssertionError('Controlled fixture uses its local hybrid backend only')
        def search_case(self,args):
            case=args['case_id'];row=self.rows[case];raw=row.text.encode()
            focus=args.get('text','');index=int(focus.rsplit(' ',1)[-1]) if focus.startswith('controlled passage ') else 0
            width=max(100,controls['lead_bytes']);start=100+index*width
            if start>=len(raw):return ToolResult({'hits':[]})
            span=[start,min(len(raw),start+width)]
            return ToolResult({'hits':[{'case_id':case,'source_hash':row.source_hash,'span_bytes':span}]})
    return ControlledTools()

class ControlledHybrid:
    def __init__(self,tools,controls):self.tools=tools;self.controls=controls;self.fingerprint='p12-controlled-local-hybrid-v1'
    def remaining(self):return {'requests':1000000,'input_tokens':1000000000}
    def usage(self):return {'requests':0,'input_tokens':0,'backend':'deterministic_mock_no_provider'}
    def search(self,text,query_case,limit,action_id):
        hits=[]
        for rank,(case,row) in enumerate(self.tools.candidate_cases.items(),1):
            raw=row.text.encode();width=min(self.controls['lead_bytes'],len(raw)-100)
            offset=100+int(sha256(text.encode()).hexdigest()[:8],16)%max(1,len(raw)-width-100)
            span=[offset,offset+width]
            lead={'case_id':case,'source_hash':row.source_hash,'span_bytes':span,'rank':rank,'score':float(100-rank),
                  'open_ref':{'case_id':case,'source_hash':row.source_hash,'passage_ids':[case+'-lead']}}
            hits.append({'case_id':case,'score':float(100-rank),'channels':{'passage_bm25':lead}})
        return {'hits':hits[:limit],'query_case':query_case,'query_sha256':sha256(text.encode()).hexdigest(),
                'request_id':'local-'+sha256(text.encode()).hexdigest(),'timings':{},'execution_mode':'offline',
                'channels':{},'model_requests':0}

def construct_controlled(controls,directory,counter):
    from pipeline_v2.agent_harness import RunIdentity,Budget
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.agent_harness.selection import select_supported_cases,selector_fingerprint
    from pipeline_v2.experiments.context_manager_v2.engine import Engine
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
    from pipeline_v2.m6 import AdaptiveConfig
    tools=make_tools(controls);hybrid=ControlledHybrid(tools,controls)
    identity=RunIdentity('p12-controlled',tools.query_case.case_id,tools.query_case.source_hash,
        fingerprint(sorted(tools.candidate_cases)),'controlled-local-index','controlled-profile','synthetic-local-model',
        counter.transport.prompt_fingerprint,tools.fingerprint,counter.transport.tokenizer_fingerprint)
    policy=InputPolicy(counter.transport,catalog_profile='compact_catalog_v1',instruction_profile='phase_instructions_v1',
        survey_completion_policy='model_controlled_v1' if controls['phase']=='survey' else 'full_coverage')
    def rerank(_query,documents):return [float(len(documents)-index) for index,_ in enumerate(documents)]
    engine=Engine(directory,identity=identity,tools=tools,count_tokens=counter,
        raw_reader=lambda case:tools.rows[case].text.encode(),
        config=AdaptiveConfig(channel='hybrid',search_limit=FIXED_POLICY['search_limit'],read_limit=3,max_reviews=50,no_progress_actions=1000000),
        hybrid_search=hybrid,gate_enabled=True,
        dual_search=DualSearch(rerank,pool_limit=FIXED_POLICY['pool_limit'],review_limit=FIXED_POLICY['review_limit']),
        counter_binding=fingerprint([identity.tokenizer_fingerprint,identity.prompt_fingerprint]),
        controller_budget=Budget(1000000,1000000,1000000000,FIXED_POLICY['input_cap'],FIXED_POLICY['output_cap']),
        input_policy=policy,selector=select_supported_cases,selector_fingerprint=selector_fingerprint(),
        survey_completion_policy='model_controlled_v1' if controls['phase']=='survey' else 'full_coverage',
        page_size=FIXED_POLICY['page_size'])
    engine.identity_check_enabled=True;engine.survey_first=True
    from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import install_controller_budget
    install_controller_budget(engine,provider_usage=True)
    return engine

def select_action(prepared,name,**values):
    from pipeline_v2.experiments.context_manager_v2.cli import choose
    branches=[row for row in prepared.get('manifest',{}).get('schema',{}).get('anyOf',[]) if row.get('properties',{}).get('action',{}).get('const')==name]
    if not branches:raise UnsupportedPoint('Required normal transition is not offered: '+name)
    branch=next((row for row in branches if all(key not in row['properties']['args'].get('properties',{}) or value in row['properties']['args']['properties'][key].get('enum',[value]) for key,value in values.items() if not isinstance(value,list))),branches[0])
    properties=branch['properties']['args'].get('properties',{})
    args=dict(values)
    for key in branch['properties']['args'].get('required',[]):
        if key in args:continue
        item=properties[key]
        if 'enum' in item:args[key]=item['enum'][0]
        elif item.get('type')=='array':
            choices=item.get('items',{}).get('enum',[]);minimum=item.get('minItems',0);args[key]=choices[:max(minimum,1)] if choices else []
        elif item.get('type')=='boolean':args[key]=True
        elif item.get('type')=='integer':args[key]=item.get('minimum',1)
        elif item.get('type')=='string':args[key]='Controlled synthetic transition evidence.'
    return choose(prepared,name,**args)

def step(engine,name,**values):
    from pipeline_v2.agent_harness.contracts import ModelReply
    prepared=engine.prepare(admit=True)
    if prepared.get('status')!='ready':raise UnsupportedPoint('Transition prepare is not ready: '+str(prepared.get('status')))
    action=select_action(prepared,name,**values)
    engine.reply(prepared['request_id'],action,telemetry=ModelReply(action,prepared['input_tokens'],0,0))
    if engine._state().pending_action is not None:engine.execute_pending()
    receipt=engine._state().last_receipt or {}
    if engine._state().final is not None or receipt.get('status')!='success':
        raise UnsupportedPoint('Normal transition failed or terminalized: '+name)
    action_result=engine._runtime.outcomes[-1] if engine._runtime.outcomes else {}
    if action_result.get('status') not in ('success','duplicate'):
        raise UnsupportedPoint('Normal action rejected: '+name+':'+str(action_result.get('reason')))
    return prepared

def open_candidate(engine,candidate=None):
    preview=engine.prepare(admit=False)
    cards=preview.get('payload',{}).get('m6',{}).get('cm_page',{}).get('candidates',[])
    handles=preview.get('manifest',{}).get('handles',{})
    target=candidate or next((row['case_id'] for row in cards if not row.get('review_complete')),None)
    branch=next((row for row in preview.get('manifest',{}).get('schema',{}).get('anyOf',[]) if row['properties']['action']['const']=='open_candidate_passages'),None)
    if branch is None:raise UnsupportedPoint('No normal candidate opening action')
    refs=branch['properties']['args']['properties'].get('candidate_ref',{}).get('enum',[])
    reference=next((reference for reference in refs if handles[reference].get('case_id')==target),None)
    if reference is None:raise UnsupportedPoint('Needed candidate is outside visible page or policy')
    step(engine,'open_candidate_passages',candidate_ref=reference)

def bootstrap(engine,controls):
    if controls['phase']=='survey':return
    preview=engine.prepare(admit=False)
    from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
    prepared=engine.prepare(admit=True)
    from pipeline_v2.agent_harness.contracts import ModelReply
    action=screen(prepared,engine.harness.m3.query_case.text)
    engine.reply(prepared['request_id'],action,telemetry=ModelReply(action,prepared['input_tokens'],0,0));engine.execute_pending()
    step(engine,'search_cases_by_issue',issue='controlled search query cycle 0')
    if controls['phase']=='review':open_candidate(engine,'candidate-000')

def stable_cycle(engine):
    current=engine.context().get('candidate_id')
    step(engine,'return_to_candidates',reason='Controlled navigation returns to the same current candidate.')
    open_candidate(engine,current)

def grow_cycle(engine,cycle):
    preview=engine.prepare(admit=False)
    names={row['properties']['action']['const'] for row in preview.get('manifest',{}).get('schema',{}).get('anyOf',[])}
    if 'continue_raw_evidence' in names:
        step(engine,'continue_raw_evidence');return
    if 'read_case_passages' in names:
        # Focus identifies a deterministic disjoint interval in the pinned raw source.
        case=engine.context().get('candidate_id')
        width=max(100,engine.harness.m3.controls['lead_bytes'])
        from pipeline_v2.experiments.context_manager_v2.passage_review import delivered
        digest=engine.harness.m3.rows[case].source_hash
        received=delivered(engine,case,digest)
        for index in range(max(0,(len(engine.store.raw_reader(case))-101)//width+1)):
            left=100+index*width;right=min(left+width,len(engine.store.raw_reader(case)))
            if not any(start<=left and end>=right for start,end in received):
                step(engine,'read_case_passages',focus='controlled passage '+str(index));return
    if 'conclude_candidate' in names:
        step(engine,'conclude_candidate',decision='not_select',disposition='insufficient_identity')
        open_candidate(engine);return
    raise UnsupportedPoint('Growing source spans exhausted; no offered native fresh read or next candidate transition')


def build_history(engine,controls):
    bootstrap(engine,controls)
    if controls['phase']!='review':
        if controls['event_target']>len(engine._events()):raise UnsupportedPoint('Representative non-Review points do not pad history to requested targets')
        return []
    log=[]
    target=controls['event_target']
    while len(engine._events())<target:
        before=len(engine._events());before_catalog=len(engine._state().catalog)
        if controls['history_family']=='stable_state':stable_cycle(engine)
        else:grow_cycle(engine,len(log)+1)
        after=len(engine._events());log.append({'before_events':before,'after_events':after,'recipe':controls['history_family'],'catalog_before':before_catalog,'catalog_after':len(engine._state().catalog)})
        if after<=before:raise UnsupportedPoint('Normal transition recipe made no durable progress')
        if len(log)>max(1,target):raise UnsupportedPoint('Bounded fixture recipe step limit')
    return log
