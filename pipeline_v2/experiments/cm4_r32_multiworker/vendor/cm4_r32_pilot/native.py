"""Native isolated Review orchestration; transport is the only network boundary."""
from pathlib import Path
from copy import deepcopy
import json,sqlite3,tempfile,shutil,os
from contextlib import contextmanager
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.evidence import normalize_result
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2 import query_review,passage_review
from . import core,native_factory
check=core.check
ACTIONS=frozenset(passage_review.ACTIONS)|{'conclude_search_query','show_context_page','continue_raw_evidence','read_case_passages','assess_passages','prioritize_query_results','report_review_blocker','read_query_span'}

def _fault(fault,phase):
    if callable(fault):fault(phase)
    else:core.fault_at(fault,phase)

def factory_for(manifest,factory):
    check(factory is None or manifest['profile']=='TEST_NATIVE','Factory override requires TEST_NATIVE profile')
    return factory or native_factory.build

def manifest(root,db):
    root=Path(root).resolve();m=core.read(root/'MANIFEST.json')
    check(m['schema']=='cm4-r32-native-pilot-v1' and m['physical_root']==str(root),'Native root/schema binding differs')
    check(core.digest(root/'MANIFEST.json')==db.execute('SELECT value FROM meta WHERE key="manifest_sha256"').fetchone()[0],'Native manifest changed')
    if m['profile']=='NATIVE':
        check({tuple(s['scope'][k] for k in ('run_id','query_case_id','search_query_id')) for s in m['sessions']}==set(core.APPROVED) and len(m['sessions'])==10,'Official pilot allowlist differs')
    else:check(m['profile']=='TEST_NATIVE','Invalid native profile')
    check(len({s['session_id'] for s in m['sessions']})==len(m['sessions']),'Duplicate native session')
    for s in m['sessions']:
        check(s['variant'] in ('BASELINE','CONTEXT'),'Native variant differs')
        if m['profile']=='NATIVE':
            check(s['session_id']==core.sid(s['scope'],s['variant']),'Native session identity differs')
            peers=[other for other in m['sessions'] if tuple(other['scope'][k] for k in ('run_id','query_case_id','search_query_id'))==tuple(s['scope'][k] for k in ('run_id','query_case_id','search_query_id'))]
            check(len(peers)==2 and {other['variant'] for other in peers}=={'BASELINE','CONTEXT'} and all(other['scope']==s['scope'] for other in peers),'Native paired scope differs')
        directory=root/'sessions'/s['session_id']
        check(all(core.digest(directory/p)==h for p,h in s['files'].items()),'Native immutable input changed')
        prefix=core.compat.events((directory/'prefix.jsonl').read_bytes());events=Ledger(directory/'native').read()
        check(events[:len(prefix)]==prefix,'Native prefix changed')
    return m

def publish(engine,session,observation):
    events=engine._events();prefix_count=session['prefix_event_count']
    if len(events)>prefix_count:
        check(events[prefix_count]['kind']=='action_started' and events[prefix_count].get('pilot_publication') is True,'Unexpected publication suffix')
        check(len(events)>prefix_count+1 and events[prefix_count+1]['kind']=='action_result','Interrupted publication blocks runtime')
        check(events[prefix_count]['action_id']==session['scope']['search_query_id'] and events[prefix_count].get('pilot_observation_sha256')==fingerprint(observation) and events[prefix_count+1]['result']['observation']==observation,'Publication binding differs')
        return
    need=observation['m6_source_need'];action={'action':'search_corpus','args':{'text':need['source_query_text'],'channel':'hybrid','limit':50,'_m6_need':deepcopy(need)}}
    engine._verify_search_permit(action,engine.context())
    with engine.harness.ledger.writer() as db:
        state=engine._state(db);check(state.in_flight is None and state.pending_action is None and state.active_action is None,'Dirty publication boundary')
        engine.harness._write(db,state,'action_started',action_id=session['scope']['search_query_id'],request_id=fingerprint(['pilot-local-publication',session['session_id']]),action=action,action_fingerprint=fingerprint(action),executes_tool=False,pilot_publication=True,pilot_observation_sha256=fingerprint(observation))
        result=normalize_result(ToolResult(deepcopy(observation),candidates=tuple(dict.fromkeys(h['case_id'] for h in observation['hits']))),state,search=True)
        engine.harness._action_result(db,state,'success',result=result,reason='pilot_locked_B2_local_publication')

def prepare(adapter,selectors,output,policy,assets_root,*,runtime_views,factory=None,fixture=False,runner_binding=None):
    from pipeline_v2.experiments.cm4_r32_multiworker.controller import CASE_RUNTIME,RUNTIMES
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import core as pool
    check(set(runtime_views)==set(RUNTIMES),"All three runtime views required")
    check(isinstance(runner_binding,dict) and set(runner_binding)=={'adapter_pins','python_version','executable','packages'} and bool(runner_binding['adapter_pins']),'Missing supplemental runner/environment binding')
    check(policy.get('profile')==('TEST_NATIVE' if fixture else 'NATIVE'),'Wrong native policy profile')
    root=Path(output).resolve();check(not root.exists(),'Native output already exists; no mock upgrades')
    for inventory in (core.read(adapter)['capture_inventory'],core.read(adapter)['original_inventory']):pool.r31.output_new(root,Path(inventory['root']).resolve())
    check(factory is None or fixture,'Factory override is fixture-only')
    with tempfile.TemporaryDirectory() as temp:
        staging=Path(temp)/'verified';mockpolicy={**policy,'profile':'MOCK_ONLY'};core.setup(adapter,selectors,staging,mockpolicy)
        old=core.read(staging/'MANIFEST.json')
        if not fixture:
            check(len(old['sessions'])==10 and {tuple(s['scope'][k] for k in ('run_id','query_case_id','search_query_id')) for s in old['sessions']}==set(core.APPROVED),'Native pilot requires exact five approved scopes')
        counts={v:sum(len({h['case_id'] for h in core.read(staging/'sessions'/s['session_id']/'observation.json')['hits']}) for s in old['sessions'] if s['variant']==v) for v in ('BASELINE','CONTEXT')}
        if not fixture:check(counts=={'BASELINE':49,'CONTEXT':45},'Pilot candidate-pair reference differs')
        root.mkdir(parents=True);sessions=[]
        for s in old['sessions']:
            s=deepcopy(s);s['runtime']=CASE_RUNTIME[s['scope']['query_case_id']];source=staging/'sessions'/s['session_id'];directory=root/'sessions'/s['session_id'];directory.mkdir(parents=True)
            for name in ('prefix.jsonl','observation.json','mapping.json','sources.json'):shutil.copyfile(source/name,directory/name)
            shutil.copytree(source/'sources',directory/'sources')
            mapping=core.read(directory/'mapping.json');plan=mapping['continuation_lineage']['local_plan'];core.write(directory/'PLAN.json',plan)
            prefix=core.compat.events((directory/'prefix.jsonl').read_bytes());s['prefix_event_count']=len(prefix)
            with Ledger(directory/'native').writer() as db:
                for event in prefix:db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(event['seq'],json.dumps({k:v for k,v in event.items() if k!='seq'},ensure_ascii=False)))
                db.commit()
            s['files']={p.relative_to(directory).as_posix():core.digest(p) for p in directory.rglob('*') if p.is_file() and 'native' not in p.relative_to(directory).parts}
            sessions.append(s)
        m={'schema':'cm4-r32-native-pilot-v1','profile':policy['profile'],'physical_root':str(root),'assets_root':str(Path(assets_root).resolve()),'runtime_views':runtime_views,'runner_binding':runner_binding,'policy':policy,'adapter_sha256':old['adapter_sha256'],'selector_sha256':old['selector_sha256'],'sessions':sessions,'prefix_accounting':old['prefix_accounting'],'candidate_pair_counts':counts,'runtime_ready':False,'factory_code':{p.name:core.digest(p) for p in Path(__file__).parent.glob('*.py')}}
        core.write(root/'MANIFEST.json',m)
        with core.registry(root,create=True) as db:
            db.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE sessions(id TEXT PRIMARY KEY,state TEXT NOT NULL,requests INTEGER NOT NULL,head TEXT); CREATE TABLE attempts(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,native_id TEXT NOT NULL,binding TEXT NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt TEXT, UNIQUE(session_id,native_id));')
            db.execute('INSERT INTO meta VALUES (?,?)',('manifest_sha256',core.digest(root/'MANIFEST.json')))
            for s in sessions:db.execute('INSERT INTO sessions VALUES (?,?,0,?)',(s['session_id'],'ACTIVE',fingerprint(Ledger(root/'sessions'/s['session_id']/'native').read())))
            db.commit()
    return status(root)

def _session(m,session_id):
    s=next((s for s in m['sessions'] if s['session_id']==session_id),None);check(s is not None,'Session outside pilot');return s

@contextmanager
def _open(root,m,s,factory):
    directory=Path(root)/'sessions'/s['session_id']
    from pipeline_v2.experiments.cm4_r32_multiworker.controller import CASE_RUNTIME
    runtime=CASE_RUNTIME[s['scope']['query_case_id']]
    view=m['runtime_views'][runtime]
    check(s.get('runtime')==runtime,'Session runtime differs')
    import pipeline_v2
    check(Path(pipeline_v2.__file__).resolve().parent.parent==Path(view['executing_root']).resolve(),'Executing runtime view differs')
    with factory_for(m,factory)(Path(view['assets_root']),directory,core.read(directory/'PLAN.json'),s,core.read(directory/'observation.json')) as (engine,transport):
        from pipeline_v2.experiments.cm4_r32_runtime_compat.openrouter_guard import OpenRouterGuard
        import requests
        guard=OpenRouterGuard(directory/'unassigned-guard')
        adapter=getattr(transport,'_fixture_http_adapter',None)
        check(adapter is None or m['profile']=='TEST_NATIVE','HTTP adapter override requires TEST_NATIVE')
        guard.install_http_fence(engine,transport,adapter or requests.adapters.HTTPAdapter(max_retries=0))
        transport._pilot_guard=guard
        yield engine,transport

def _fence(root,m,s,engine,*,allow_pending=False):
    check(not (Path(root)/'STOP.json').exists(),'Pilot stopped')
    for name,digest in m['factory_code'].items():check(core.digest(Path(__file__).parent/name)==digest,'Pilot implementation changed')
    state=engine.state();context=engine.context();query=query_review.active(engine._events(),context)
    check(query is not None and query['query_id']==s['scope']['search_query_id'] and query['need_id']==s['scope']['need_id'],'Active search query differs')
    check(state.config['identity']['query_id']==s['scope']['query_case_id'],'Native query case differs')
    check(not state.final and not state.active_action,'Terminal or interrupted action')
    if not allow_pending:check(state.in_flight is None and state.pending_action is None,'Unresolved native request')
    return state

def preflight(root,*,factory=None,runtime=None):
    with core.registry(root) as db:
        m=manifest(root,db);rows=[]
        for s in m['sessions']:
            if runtime is not None and s.get('runtime')!=runtime:continue
            with _open(root,m,s,factory) as (engine,transport):
                events=engine._events();prior=db.execute('SELECT head FROM sessions WHERE id=?',(s['session_id'],)).fetchone()[0]
                check(fingerprint(events)==prior,'Native ledger diverged')
                publish(engine,s,core.read(Path(root)/'sessions'/s['session_id']/'observation.json'))
                _fence(root,m,s,engine)
                request=engine.prepare(admit=False);_prepared_guard(m,s,engine,transport,request)
                check(request['input_tokens']<=m['policy']['input_token_cap'],'Native fit exceeds pilot cap')
                check(getattr(transport,'api',{}).get('model',getattr(transport,'_model',getattr(transport,'model',None)))==m['policy']['model'],'Native model differs')
                rows.append({'session_id':s['session_id'],'request_id':request['manifest']['request_id'],'input_tokens':request['input_tokens'],'payload_sha256':fingerprint(request['payload']),'schema_sha256':fingerprint(request['manifest']['schema']),'profile':m['profile']})
                db.execute('UPDATE sessions SET head=? WHERE id=?',(fingerprint(engine._events()),s['session_id']));db.commit()
        result={'status':'PREFLIGHT_VERIFIED','profile':m['profile'],'operational_ready':m['profile']=='NATIVE','rows':rows,'manifest_sha256':core.digest(Path(root)/'MANIFEST.json')}
        path=Path(root)/('PREFLIGHT-'+runtime+'.json' if runtime else 'PREFLIGHT.json')
        if path.exists():check(core.read(path)==result,'Preflight changed')
        else:core.write(path,result)
        return result

def verify(root,*,factory=None):return preflight(root,factory=factory)
def seal(root):
    with core.registry(root) as db:
        check(manifest(root,db)['profile']=='NATIVE','TEST_NATIVE cannot be operationally sealed')
    preflight(root)
    with core.registry(root) as db:
        m=manifest(root,db);check(m['profile']=='NATIVE','TEST_NATIVE cannot be operationally sealed')
        p=core.read(Path(root)/'PREFLIGHT.json');check(p['manifest_sha256']==core.digest(Path(root)/'MANIFEST.json') and p['operational_ready'],'Missing native preflight')
        value={'manifest_sha256':core.digest(Path(root)/'MANIFEST.json'),'preflight_sha256':core.digest(Path(root)/'PREFLIGHT.json'),'physical_root':str(Path(root).resolve())};core.write(Path(root)/'SEALED.json',value);return value

def stop(root):
    path=Path(root)/'STOP.json'
    if not path.exists():core.write(path,{'stop_requested':True})
    return {'status':'STOP_REQUESTED'}

def _transport_costs(root,sessions):
    from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
    rows=[]
    for session in sessions:
        directory=Path(root)/'sessions'/session['session_id']/'transport'/'openrouter_requests'
        row={'session_id':session['session_id'],'journal':str(directory),'cost_usd':'UNKNOWN','scope':'Native transport attempts only; known subtotal excludes unknown fees and inherited prefix'}
        if not any(directory.glob('*/attempt.json')):
            row['classification']='UNKNOWN_MISSING_JOURNAL'
        else:
            reader=object.__new__(OpenRouterQwenTransport)
            reader.directory=directory;reader.api={'max_cost_usd':None}
            try:
                row['summary']=reader.cost_summary()
                row['classification']='TRANSPORT_JOURNAL_SUBTOTAL'
            except (OSError,ValueError,KeyError,TypeError) as exc:
                row['classification']='UNKNOWN_UNREADABLE_JOURNAL';row['error_type']=type(exc).__name__
        rows.append(row)
    return rows


def status(root):
    # Read-only observer does not wait for the exclusive writer/network operation.
    root=Path(root);db=sqlite3.connect('file:'+str(root/'registry.sqlite3')+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    try:
        attempts=[dict(r) for r in db.execute('SELECT * FROM attempts')]
        frozen=core.read(root/'MANIFEST.json');prefix_cost_refs=[];seen=set()
        for session in frozen['sessions']:
            sha=session['files']['prefix.jsonl']
            prefix_id=session['prefix_id']
            if prefix_id in seen:continue
            seen.add(prefix_id)
            prefix_cost_refs.append({'path':str(root/'sessions'/session['session_id']/'prefix.jsonl'),'sha256':sha,'prefix_ids':[prefix_id],'cost_usd':'UNKNOWN','evidence':'Original request_result transport metadata, including errors/retries; shared prefix referenced once'})
        return {'profile':core.read(root/'MANIFEST.json')['profile'],'stopped':(root/'STOP.json').exists(),'sessions':[dict(r) for r in db.execute('SELECT * FROM sessions')],'attempts':attempts,'prefix_accounting':frozen['prefix_accounting'],'prefix_cost_evidence':prefix_cost_refs,'native_transport_costs':_transport_costs(root,frozen['sessions']),'session_scopes':[{'session_id':item['session_id'],'scope':item['scope'],'variant':item['variant'],'native_ledger_path':str(root/'sessions'/item['session_id']/'native')} for item in frozen['sessions']],'accounting':{'new_attempts':len(attempts),'unresolved_attempts':sum(r['state']!='SUCCESS' for r in attempts),'reserved_input_tokens':sum(json.loads(r['reservation'])['input_tokens'] for r in attempts),'reserved_output_tokens':sum(json.loads(r['reservation'])['output_tokens'] for r in attempts),'cost_usd':'UNKNOWN','cost_evidence':'Per-attempt raw transport metadata retained; no absent fees converted to zero','prefix_ownership':'Shared prefix charged once by prefix_id; never sum the two child ledgers'},'diagnostic_only':True}

    finally:db.close()


def _prepared_guard(m,s,engine,transport,prepared):
    check(prepared['status']=='ready','Native request not ready')
    from dataclasses import asdict
    plan=core.read(Path(engine.harness.ledger.path).parent/'PLAN.json')
    check(asdict(engine.harness.budget)==plan['settings']['budget'],'Full native budget differs from PLAN')
    model=getattr(transport,'api',{}).get('model',getattr(transport,'_model',getattr(transport,'model',None)))
    check(model==m['policy']['model'],'Native model differs')
    check(engine.harness.budget.max_payload_tokens==m['policy']['input_token_cap'] and prepared['input_tokens']<=m['policy']['input_token_cap'] and engine.harness.budget.max_output_tokens==m['policy']['output_token_cap'],'Native token cap differs')
    names={b['properties']['action']['const'] for b in prepared['manifest']['schema'].get('anyOf',[])}
    check(bool(names) and names<=ACTIONS,'Native request offers action outside Review')
    check(prepared['manifest']['dispatch_m6']['query_review']['query_id']==s['scope']['search_query_id'],'Request search query differs')

def execute(root,session_id,*,factory=None,fault=None):
    root=Path(root)
    with core.registry(root) as db:
        m=manifest(root,db);s=_session(m,session_id)
        preflight_record=core.read(root/'PREFLIGHT.json')
        check(preflight_record['manifest_sha256']==core.digest(root/'MANIFEST.json') and len(preflight_record['rows'])==10 and {r['session_id'] for r in preflight_record['rows']}=={item['session_id'] for item in m['sessions']},'Missing complete cross-runtime preflight')
        if m['profile']=='NATIVE':
            seal_record=core.read(root/'SEALED.json')
            check(seal_record['manifest_sha256']==core.digest(root/'MANIFEST.json') and seal_record['preflight_sha256']==core.digest(root/'PREFLIGHT.json'),'Native seal differs')
        check(not db.execute("SELECT 1 FROM attempts WHERE state!='SUCCESS'").fetchone(),'Unresolved request blocks all egress')
        session=db.execute('SELECT * FROM sessions WHERE id=?',(session_id,)).fetchone()
        check(session['state']=='ACTIVE' and session['requests']<m['policy']['max_requests'],'Session complete or quota exhausted')
        with _open(root,m,s,factory) as (engine,transport):
            guard=transport._pilot_guard
            guard.journal=root/'attempts'/('guard-'+session_id+'-'+str(session['requests']))
            guard.journal.parent.mkdir(exist_ok=True)
            check(fingerprint(engine._events())==session['head'],'Native ledger diverged')
            _fence(root,m,s,engine)
            preview=engine.prepare(admit=False);_prepared_guard(m,s,engine,transport,preview)
            _fault(fault,'before_admission')
            binding=fingerprint([session_id,preview['manifest']['request_id'],preview['payload'],preview['manifest']])
            attempt_id=fingerprint([session_id,preview['manifest']['request_id']])
            reservation={'input_tokens':preview['input_tokens'],'output_tokens':m['policy']['output_token_cap'],'cost_usd':None,'prior_head':session['head']}
            db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,?,?)',(attempt_id,session_id,preview['manifest']['request_id'],binding,'INTENT',json.dumps(reservation),None))
            db.execute('UPDATE sessions SET requests=requests+1 WHERE id=?',(session_id,));db.commit()
            folder=root/'attempts'/attempt_id;folder.mkdir(parents=True)
            core.write(folder/'prepared.json',preview)
            core.write(folder/'prior_events.json',{'head':session['head'],'events':engine._events()})
            _fault(fault,'after_intent')
            admitted=engine.prepare();_fault(fault,'after_native_admission');_prepared_guard(m,s,engine,transport,admitted)
            check(fingerprint([session_id,admitted['request_id'],admitted['payload'],admitted['manifest']])==binding,'Admission differs from preview')
            core.write(folder/'admission.json',engine.state().requests[admitted['request_id']])
            db.execute('UPDATE attempts SET state="ADMITTED" WHERE id=?',(attempt_id,));db.execute('UPDATE sessions SET head=? WHERE id=?',(fingerprint(engine._events()),session_id));db.commit()
            _fault(fault,'after_admission')
            _fence(root,m,s,engine,allow_pending=True)
            db.execute('UPDATE attempts SET state="SENDING" WHERE id=?',(attempt_id,));db.commit()
            _fault(fault,'before_transport')
            from pipeline_v2.agent_harness.contracts import encode
            submission_attempted=False
            try:
                spec=admitted['manifest'].get('cm_prompt_spec')
                body=encode(admitted['payload'])
                _fence(root,m,s,engine,allow_pending=True)
                submission_attempted=True
                def send_native(payload,binding):
                    result=transport.send_frozen(payload,admitted['request_id'],admitted['manifest']['schema'],spec) if spec is not None else transport.send_structured(payload,admitted['request_id'],admitted['manifest']['schema'])
                    return dict(status='success',binding=binding,raw_model_reply=result.action,input_tokens=result.input_tokens,output_tokens=result.output_tokens,provider_latency_ms=result.latency_ms,native_receipt=deepcopy(transport.receipts[-1]))
                request_manifest=admitted['manifest']
                admission=dict(engine.state().in_flight,payload_sha256=request_manifest['payload_sha256'])
                guarded=guard.send(payload_bytes=body,request_id=admitted['request_id'],schema=request_manifest['schema'],spec=spec,admission=admission,source_revision=request_manifest['source_revision'],canonical=request_manifest['excerpts'],aliases=request_manifest['wire_aliases'],sources=engine.store.raw_reader,transport=send_native)
                guard.authorize_native(guarded,engine,admitted['request_id'])
                from pipeline_v2.agent_harness.contracts import ModelReply
                reply=ModelReply(guarded['raw_model_reply'],guarded['input_tokens'],guarded['output_tokens'],guarded['provider_latency_ms'])
            except BaseException as exc:
                metadata=deepcopy(transport.receipts[-1]) if getattr(transport,'receipts',None) else {}
                if not submission_attempted:
                    metadata={'request_id':admitted['request_id'],'submission_attempted':False,'input_tokens':0,'output_tokens':0,'cost_usd':0,'abort_reason':str(exc)}
                error={'request_id':admitted['request_id'],'binding':binding,'error_type':type(exc).__name__,'metadata':metadata,'input_tokens':getattr(exc,'input_tokens',None) if submission_attempted else 0,'output_tokens':getattr(exc,'output_tokens',None) if submission_attempted else 0,'unknown':getattr(exc,'unknown',True) if submission_attempted else False}
                core.write(folder/'error.json',error)
                from types import SimpleNamespace
                telemetry=exc if submission_attempted else SimpleNamespace(input_tokens=0,output_tokens=0,latency_ms=0)
                try:engine.reply(admitted['request_id'],status='unknown' if error['unknown'] else 'error',telemetry=telemetry,transport_metadata=metadata,error=type(exc).__name__)
                finally:
                    db.execute('UPDATE attempts SET state=?,receipt=? WHERE id=?',('UNKNOWN' if error['unknown'] else 'ERROR',json.dumps(error),attempt_id));db.execute('UPDATE sessions SET head=? WHERE id=?',(fingerprint(engine._events()),session_id));db.commit()
                raise
            _fault(fault,'after_transport')
            metadata=deepcopy(transport.receipts[-1]) if getattr(transport,'receipts',None) else {}
            receipt={'request_id':admitted['request_id'],'binding':binding,'action':reply.action,'input_tokens':reply.input_tokens,'output_tokens':reply.output_tokens,'latency_ms':reply.latency_ms,'metadata':metadata}
            # Retain incurred usage before validating any transport or action fields.
            core.write(folder/'receipt.json',receipt)
            db.execute('UPDATE attempts SET state="RECEIVED",receipt=? WHERE id=?',(json.dumps(receipt),attempt_id));db.commit()
            _fault(fault,'after_receipt')
            try:
                _validate_receipt(receipt,admitted['request_id'],m)
            except Exception:
                engine.reply(admitted['request_id'],status='error',telemetry=reply,transport_metadata=metadata,error='pilot_invalid_receipt')
                db.execute('UPDATE attempts SET state="UNKNOWN",receipt=? WHERE id=?',(json.dumps(receipt),attempt_id));db.execute('UPDATE sessions SET head=? WHERE id=?',(fingerprint(engine._events()),session_id));db.commit()
                raise
            _commit(engine,receipt,fence=lambda:_fence(root,m,s,engine,allow_pending=True),fault=fault)
            _fault(fault,'before_commit')
            _finish(db,attempt_id,session_id,engine,receipt,s)
            _fault(fault,'after_commit')
    return status(root)

def _validate_receipt(receipt,request_id,m):
    check(receipt.get('metadata',{}).get('request_id')==request_id,'Transport receipt request differs')
    check(type(receipt['input_tokens']) is int and receipt['input_tokens']>=0 and type(receipt['output_tokens']) is int and 0<=receipt['output_tokens']<=m['policy']['output_token_cap'],'Unknown or invalid provider usage')
    from pipeline_v2.agent_harness.schema import parse_model_response
    action=parse_model_response(receipt['action']) if isinstance(receipt['action'],str) else receipt['action']
    check(isinstance(action,dict) and action.get('action') in ACTIONS,'Provider action outside Review')


def _commit(engine,receipt,*,fence=None,fault=None):
    from pipeline_v2.agent_harness.contracts import ModelReply
    current=engine.state()
    check(current.in_flight is not None or current.pending_action is not None or (current.last_receipt or {}).get('request_id')==receipt['request_id'],'Receipt does not bind native state')
    if current.pending_action:check(current.pending_action['request_id']==receipt['request_id'],'Pending action receipt differs')
    if current.in_flight:
        check(current.in_flight['request_id']==receipt['request_id'],'Receipt in-flight differs')
        if fence:fence()
        engine.reply(receipt['request_id'],action=receipt['action'],telemetry=ModelReply(receipt['action'],receipt['input_tokens'],receipt['output_tokens'],receipt['latency_ms']),transport_metadata=receipt['metadata'])
    _fault(fault,'after_reply')
    if engine.state().pending_action:
        if fence:fence()
        check(engine.state().pending_action['action']['action'] in ACTIONS,'Reply action outside Review')
        original_write=engine.harness._write
        if callable(fault):
            def fixture_write(db,state,kind,**fields):
                result=original_write(db,state,kind,**fields)
                # Ledger.append commits its SQLite transaction before returning.
                # The real native action remains interrupted after this boundary.
                if kind=='action_started':_fault(fault,'after_action_started')
                return result
            engine.harness._write=fixture_write
        try:engine.execute_pending()
        finally:engine.harness._write=original_write
        _fault(fault,'after_action_commit')
    check(not engine.state().in_flight and not engine.state().active_action,'Receipt commit incomplete')
    check((engine.state().last_receipt or {}).get('status')=='success' and engine.state().last_receipt.get('request_id')==receipt['request_id'],'Native receipt rejected')

def _finish(db,attempt_id,session_id,engine,receipt,s):
    query=query_review.queries(engine._events(),engine.context()).get(s['scope']['search_query_id'])
    complete=bool(query and query.get('conclusion'))
    db.execute('UPDATE attempts SET state="SUCCESS",receipt=? WHERE id=?',(json.dumps(receipt),attempt_id))
    db.execute('UPDATE sessions SET head=?,state=? WHERE id=?',(fingerprint(engine._events()),'COMPLETE' if complete else 'ACTIVE',session_id));db.commit()

def _recover_guard(root,row,session,engine,transport):
    from dataclasses import asdict
    from hashlib import sha256
    from pipeline_v2.experiments.cm4_r32_runtime_compat.delivery_guard import encode,strict_json
    guard=transport._pilot_guard
    # Request counters remain reserved across all crashes, including UNKNOWN.
    db=sqlite3.connect((Path(root)/'registry.sqlite3').as_uri()+'?mode=ro',uri=True)
    try:count=db.execute('SELECT requests FROM sessions WHERE id=?',(row['session_id'],)).fetchone()[0]
    finally:db.close()
    guard.journal=Path(root)/'attempts'/('guard-'+row['session_id']+'-'+str(count-1))
    if engine.state().in_flight is not None:
        receipt=guard.recover_native(row['native_id'])
        guard.authorize_native(receipt,engine,row['native_id'])
        return dict(request_id=row['native_id'],binding=row['binding'],action=receipt['raw_model_reply'],input_tokens=receipt['input_tokens'],output_tokens=receipt['output_tokens'],latency_ms=receipt['provider_latency_ms'],metadata=receipt['native_receipt'])
    proof=strict_json(Path(str(guard.journal)+'.wire').read_bytes())
    response=strict_json(Path(str(guard.journal)+'.http_response').read_bytes())
    expected=sha256(encode(dict(identity=asdict(engine.harness.identity),ledger=str(engine.harness.ledger.path.resolve())))).hexdigest()
    check(proof['session_sha256']==expected and proof['binding']['request_id']==row['native_id'],'Committed guard session differs')
    folder=transport.directory/row['native_id']
    check(sha256((folder/'attempt.json').read_bytes()).hexdigest()==proof['attempt_sha256'],'Committed guard attempt differs')
    saved=strict_json((folder/'response.json').read_bytes())
    check(saved['body']==response['body'] and saved['status_code']==response['status_code'],'Committed guard response differs')
    proof_path=Path(str(guard.journal)+'.success')
    if not proof_path.is_file():proof_path=Path(str(guard.journal)+'.recovered')
    durable=strict_json(proof_path.read_bytes())
    check(durable['status']=='SUCCESS' and durable['binding']==proof['binding'],'Committed guard receipt differs')
    return None


def resume(root,*,factory=None,runtime=None,fault=None):
    root=Path(root)
    with core.registry(root) as db:
        m=manifest(root,db)
        for row in db.execute("SELECT * FROM attempts WHERE state!='SUCCESS'").fetchall():
            s=_session(m,row['session_id'])
            if runtime is not None and s.get('runtime')!=runtime:continue
            if row['state']=='ERROR':
                error=core.read(root/'attempts'/row['id']/'error.json')
                check(error.get('request_id')==row['native_id'] and error.get('binding')==row['binding'] and error.get('unknown') is False and json.loads(row['receipt'])==error,'Confirmed error proof differs')
                continue
            path=root/'attempts'/row['id']/'receipt.json'
            if not path.exists():
                try:
                    with _open(root,m,s,factory) as (engine,transport):
                        recovered=_recover_guard(root,row,s,engine,transport)
                        _fault(fault,'after_guard_recovery')
                        check(recovered is not None,'Missing recoverable native response')
                        core.write(path,recovered)
                        _fault(fault,'after_recovery_receipt')
                except Exception:
                    db.execute('UPDATE attempts SET state="UNKNOWN" WHERE id=?',(row['id'],));db.commit();continue
            receipt=core.read(path);prepared=core.read(path.parent/'prepared.json')
            check(receipt['binding']==row['binding'] and receipt['request_id']==row['native_id'] and fingerprint([row['session_id'],prepared['manifest']['request_id'],prepared['payload'],prepared['manifest']])==row['binding'],'Recovered receipt binding differs')
            s=_session(m,row['session_id'])
            with _open(root,m,s,factory) as (engine,transport):
                recovered=_recover_guard(root,row,s,engine,transport)
                if recovered is not None:receipt=recovered
                prior=core.read(path.parent/'prior_events.json')
                events=engine._events();base=prior['events']
                check(fingerprint(base)==prior['head']==json.loads(row['reservation'])['prior_head'] and events[:len(base)]==base,'Recovered prior prefix differs')
                registered=db.execute('SELECT head FROM sessions WHERE id=?',(row['session_id'],)).fetchone()[0]
                check(registered in (prior['head'],fingerprint(events[:len(base)+1])),'Registry native head differs')
                suffix=events[len(base):]
                kinds=[e['kind'] for e in suffix]
                stages=['request_admitted','request_result','action_started','action_result']
                check(1<=len(suffix)<=4 and kinds==stages[:len(suffix)],'Unrecognized native append suffix')
                admission=engine.state().requests.get(row['native_id'])
                from pipeline_v2.agent_harness.contracts import encode
                check(admission is not None and admission==suffix[0] and admission.get('request_id')==row['native_id'] and admission.get('retry_of') is None,'Recovered admission differs')
                check(admission.get('payload')==encode(prepared['payload']).decode('utf-8'),'Recovered admission payload differs')
                check(engine._manifest(admission)==prepared['manifest'],'Recovered native manifest differs')
                check(admission.get('admitted_input_tokens')==prepared['input_tokens'] and admission.get('output_token_cap')==m['policy']['output_token_cap'] and admission.get('cm_prompt_spec')==prepared['manifest'].get('cm_prompt_spec'),'Recovered admission caps/spec differ')
                saved=path.parent/'admission.json'
                if saved.exists():check(core.read(saved)==admission,'Recovered admission snapshot differs')
                check(admission.get('cm_search_query_id')==s['scope']['search_query_id'],'Recovered admission search query differs')
                _prepared_guard(m,s,engine,transport,prepared)
                _validate_receipt(receipt,row['native_id'],m)
                if len(suffix)>=2:
                    result=suffix[1]
                    check(result.get('request_id')==row['native_id'] and result.get('status')=='success' and result.get('raw_model_reply')==receipt['action'] and result.get('input_tokens')==receipt['input_tokens'] and result.get('output_tokens')==receipt['output_tokens'] and result.get('transport_metadata')==receipt['metadata'],'Recovered native receipt differs')
                if len(suffix)>=3:
                    started=suffix[2]
                    check(started.get('action')==suffix[1].get('action') and started.get('request_id')==row['native_id'] and started.get('action_id')==fingerprint([row['native_id'],'action']) and started.get('action_fingerprint')==fingerprint(started.get('action')) and started.get('action',{}).get('action') in ACTIONS,'Recovered native action differs')
                if len(suffix)==4:check(suffix[3].get('action_id')==suffix[2]['action_id'] and suffix[3].get('status') in ('success','duplicate'),'Recovered native action outcome differs')
                _commit(engine,receipt,fence=lambda:_fence(root,m,s,engine,allow_pending=True),fault=fault)
                _fault(fault,'before_recovery_commit')
                _finish(db,row['id'],row['session_id'],engine,receipt,s)
                _fault(fault,'after_recovery_commit')
    return status(root)
