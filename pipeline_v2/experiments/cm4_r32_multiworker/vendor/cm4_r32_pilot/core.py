"""Durable mock pilot. No provider, helper, retrieval or runtime campaign entry."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from contextlib import contextmanager
import json,sqlite3,tempfile,os
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import compat
from pipeline_v2.experiments.context_manager_v2 import passage_review

APPROVED=(
('PROD_SELECTED10_EVFIX','016438.txt','3a111eb63a705ff7794113ab4112e9d0ebbc825a1aadecc18fbf6fbe9c431595'),
('PROD_SELECTED10_EVFIX','024310.txt','1817549ab2003a96c8aa1b4a2fab81476ed02aef6a56d9462d3825f195b129fd'),
('PROD_CONTINUE_C74BFD','028250.txt','93fa25daad49ad8819d67e8bc36dec7186d07e216df96d95e1f9d258e4a1e058'),
('PROD_CONTINUE_C74BFD','038947.txt','b2a2fa522f2ec8ed22932a95b9ed18e662adf675720d78f7828171dfa031c81f'),
('PROD_SELECTED10_EVFIX','053591.txt','f5ec8c8d69bfe189d4c5134c4fe659a5b1491af6eff6c8789f8972d0871a55f9'))
ACTIONS=frozenset(passage_review.ACTIONS)|{'conclude_search_query'}

def check(ok,reason):
    if not ok:raise ValueError(reason)

def read(path):
    from pipeline_v2.experiments.cm4_r32_runtime_compat.delivery_guard import strict_json
    return strict_json(Path(path).read_bytes())
def write(path,value):
    with Path(path).open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,sort_keys=True,ensure_ascii=False,allow_nan=False);stream.flush();os.fsync(stream.fileno())
def prefix_usage(raw):
    native=RunState(compat.events(raw))
    try:return {'status':'KNOWN','usage':native.usage()}
    except (KeyError,TypeError):return {'status':'UNKNOWN','reason':'Prefix missing native accounting fields','requests':deepcopy(native.requests),'receipts':deepcopy(native.receipts)}

def digest(path):return sha256(Path(path).read_bytes()).hexdigest()
def sid(scope,variant):return fingerprint(['cm4-r32-pilot',scope,variant])

@contextmanager
def registry(root, *, create=False):
    # Native Ledger.writer uses an OS-released SQLite exclusive writer lock.
    with Ledger(Path(root)/'lock').writer():
        path=(Path(root)/'registry.sqlite3').resolve()
        if not create:check(path.is_file(),'Missing durable pilot registry')
        db=sqlite3.connect(str(path) if create else path.as_uri()+'?mode=rw',uri=not create);db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA synchronous=FULL')
            yield db
        finally:db.close()

def setup(adapter_manifest,state_manifest,output,policy):
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import core as pool,state
    check(set(policy)=={'profile','model','max_requests','input_token_cap','output_token_cap'},'Invalid pilot policy')
    check(policy['profile']=='MOCK_ONLY','Only MOCK_ONLY profile implemented')
    check(isinstance(policy['model'],str) and bool(policy['model']),'Missing model')
    check(all(type(policy[k]) is int and policy[k]>0 for k in ('max_requests','input_token_cap','output_token_cap')),'Invalid quota')
    root=Path(output).resolve();check(not root.exists(),'Output already exists')
    adapter_path=Path(adapter_manifest).resolve();selector_path=Path(state_manifest).resolve()
    adapter_sha=digest(adapter_path);selector_sha=digest(selector_path)
    adapter=read(adapter_path);selector=read(selector_path)
    for inventory in (adapter['capture_inventory'],adapter['original_inventory']):pool.r31.output_new(root,Path(inventory['root']).resolve())
    check(selector['schema']=='cm4-b2-pool-state-probe-v2','Event-linked selector v2 required')
    check(selector['adapter_manifest_sha256']==digest(adapter_path),'Selector/adapter binding differs')
    with tempfile.TemporaryDirectory() as temporary:
        inspected=Path(temporary)/'static';summary=pool.inspect(adapter_path,inspected)
        check(summary['status']=='RECONSTRUCTED','Official static adapter is incomplete')
        observations=read(inspected/'OBSERVATIONS.json')
    capture=Path(adapter['capture_inventory']['root']).resolve();files=adapter['capture_inventory']['files']
    selected=selector['prefixes'];check(bool(selected) and len(selected)<=5,'Pilot selects one to five first-search scopes')
    check(len({pool.scope(e['scope'])[:2] for e in selected})==len(selected),'Duplicate query case selection')
    packets={pool.scope(e['scope']):read(pool.r31.bound(capture,e['packet'],files)) for e in adapter['captures']}
    prepared=[]
    for entry in selected:
        scope=entry['scope'];key=pool.scope(scope);packet=packets[key]
        check(packet.get('provenance_path')==entry['provenance_path'],'Static/state provenance differs')
        raw,mapping,boundary=compat.boundary(capture,files,entry['provenance_path'],scope)
        proof,history,_=compat.load(capture,files,entry['provenance_path'],scope)
        check(compat.search_link(history,scope)[2]['result']['observation']==packet['baseline_observation'],'Original observation differs')
        obs={e['variant']:e['observation'] for e in observations if tuple(e[k] for k in pool.SCOPE)==key}
        sources={case:pool.r31.bound(capture,name,files).read_bytes() for case,name in packet['sources'].items()}
        branches=state.fork_states(raw,boundary['prefix_sha256'],scope,obs,sources,mapping)
        prepared.append((scope,raw,mapping,boundary,obs,sources,branches))
    for inventory in (adapter['capture_inventory'],adapter['original_inventory']):pool.verified_inventory(Path(inventory['root']),inventory['files'])
    check(digest(adapter_path)==adapter_sha and digest(selector_path)==selector_sha,'Input manifest changed during validation')
    root.mkdir(parents=True);sessions=[];prefixes={}
    for scope,raw,mapping,boundary,obs,sources,branches in prepared:
        prefix_id=fingerprint([mapping['ledger_sha256'],boundary['prefix_sha256']]);prefixes[prefix_id]={'prefix_sha256':boundary['prefix_sha256'],'source_ledger_sha256':mapping['ledger_sha256'],'usage':prefix_usage(raw),'shared_prefix_counted_once':True}
        for variant in ('BASELINE','CONTEXT'):
            session_id=sid(scope,variant);directory=root/'sessions'/session_id;directory.mkdir(parents=True)
            (directory/'prefix.jsonl').write_bytes(raw)
            write(directory/'observation.json',obs[variant]);write(directory/'mapping.json',mapping);write(directory/'context.json',branches[variant].context)
            source_dir=directory/'sources';source_dir.mkdir();sourcefiles={}
            for case,content in sources.items():
                name=fingerprint(case)+'.bin';(source_dir/name).write_bytes(content);sourcefiles[case]=name
            write(directory/'sources.json',sourcefiles)
            child=Ledger(directory/'native')
            with child.writer() as db:
                for event in compat.events(raw):db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(event['seq'],json.dumps({k:v for k,v in event.items() if k!='seq'},ensure_ascii=False)))
                db.commit()
                child.append(db,'pilot_observation_imported',scope=scope,variant=variant,search_action_id=scope['search_query_id'],observation_sha256=digest(directory/'observation.json'),prefix_sha256=boundary['prefix_sha256'],classification='MOCK_HOST_MATERIALIZATION_NO_GRANTS',permission_grants=[],cm_context=branches[variant].context)
            immutable={p.relative_to(directory).as_posix():digest(p) for p in directory.rglob('*') if p.is_file() and 'native' not in p.relative_to(directory).parts}
            sessions.append({'session_id':session_id,'scope':scope,'variant':variant,'prefix_id':prefix_id,'boundary':boundary,'files':immutable,'initial_state_binding':branches[variant].initial_binding})
    manifest={'schema':'cm4-r32-pilot-mock-v1','policy':policy,'adapter_sha256':adapter_sha,'selector_sha256':selector_sha,'sessions':sessions,'prefix_accounting':prefixes,'runtime_ready':False,'profile':'MOCK_ONLY','physical_root':str(root)}
    check(digest(adapter_path)==adapter_sha and digest(selector_path)==selector_sha,'Input manifest changed during import')
    for inventory in (adapter['capture_inventory'],adapter['original_inventory']):pool.verified_inventory(Path(inventory['root']),inventory['files'])
    write(root/'MANIFEST.json',manifest)
    with registry(root,create=True) as db:
        db.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE sessions(id TEXT PRIMARY KEY,state TEXT NOT NULL,requests INTEGER NOT NULL); CREATE TABLE attempts(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,request_key TEXT NOT NULL,binding TEXT NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt TEXT,action TEXT NOT NULL, UNIQUE(session_id,request_key));')
        db.execute('INSERT INTO meta VALUES (?,?)',('manifest_sha256',digest(root/'MANIFEST.json')))
        db.execute('INSERT INTO meta VALUES (?,?)',('stopped','false'))
        for session in sessions:db.execute('INSERT INTO sessions VALUES (?,?,0)',(session['session_id'],'ACTIVE'))
        db.commit()
    return status(root)

def verify(root,db):
    root=Path(root);manifest=read(root/'MANIFEST.json')
    check(digest(root/'MANIFEST.json')==db.execute('SELECT value FROM meta WHERE key=?',('manifest_sha256',)).fetchone()[0],'Manifest changed')
    check(manifest.get('physical_root')==str(root.resolve()),'Copied pilot root cannot execute')
    check(manifest['profile']=='MOCK_ONLY' and manifest['runtime_ready'] is False,'Invalid mock readiness')
    for session in manifest['sessions']:
        directory=root/'sessions'/session['session_id']
        check(all(digest(directory/path)==value for path,value in session['files'].items()),'Immutable session source changed')
        events=Ledger(directory/'native').read();prefix=compat.events((directory/'prefix.jsonl').read_bytes())
        check(events[:len(prefix)]==prefix,'Child ledger prefix changed')
        check(len(events)==len(prefix)+1 and events[-1]['kind']=='pilot_observation_imported','Unexpected native ledger suffix')
        check(events[-1]['cm_context']==read(directory/'context.json'),'Publication context changed')
        check(events[-1]['observation_sha256']==digest(directory/'observation.json'),'Publication binding changed')
    return manifest

def materialize(root,session_id):
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import state
    with registry(root) as db:
        manifest=verify(root,db);session=next(s for s in manifest['sessions'] if s['session_id']==session_id)
        directory=Path(root)/'sessions'/session_id;scope=session['scope']
        raw=(directory/'prefix.jsonl').read_bytes();obs=read(directory/'observation.json');mapping=read(directory/'mapping.json')
        # The counterpart is used only for initial equality validation, never persisted as this arm.
        branches=state.fork_states(raw,session['boundary']['prefix_sha256'],scope,{'BASELINE':deepcopy(obs),'CONTEXT':deepcopy(obs)},{case:(directory/'sources'/name).read_bytes() for case,name in read(directory/'sources.json').items()},mapping)
        return branches[session['variant']]

class MockTransport:
    def __init__(self,*,fail=False):self.calls=[];self.fail=fail
    def __call__(self,payload):
        self.calls.append(deepcopy(payload))
        if self.fail:raise TimeoutError('mock timeout after egress')
        return {'request_id':payload['request_id'],'binding':payload['binding'],'status':'success','usage':{'input_tokens':payload['action']['input_tokens'],'output_tokens':0,'cost_usd':None},'classification':'MOCK_RECEIPT'}

def fault_at(actual,wanted):
    if actual==wanted:raise RuntimeError('Injected crash: '+wanted)

def validate_receipt(receipt,request_id,binding,reservation):
    check(isinstance(receipt,dict) and receipt.get('request_id')==request_id and receipt.get('binding')==binding and receipt.get('status')=='success' and receipt.get('classification')=='MOCK_RECEIPT','Invalid receipt binding')
    usage=receipt.get('usage',{})
    check(all(type(usage.get(k)) is int and 0<=usage[k]<=reservation[k] for k in ('input_tokens','output_tokens')),'Invalid receipt usage')

def simulate(root,session_id,action,transport,*,fault=None):
    check(type(transport) is MockTransport,'Only built-in mock transport allowed')
    root=Path(root)
    with registry(root) as db:
        manifest=verify(root,db);policy=manifest['policy']
        check(db.execute('SELECT value FROM meta WHERE key="stopped"').fetchone()[0]=='false','Pilot stopped')
        check(not db.execute("SELECT 1 FROM attempts WHERE state IN ('ADMITTED','SENDING','UNKNOWN','RECEIPT')").fetchone(),'Unresolved request blocks all egress')
        session=next((s for s in manifest['sessions'] if s['session_id']==session_id),None);check(session is not None,'Unknown session')
        check(set(action)=={'scope','variant','need_id','model','action','args','input_tokens','output_tokens','request_key'},'Invalid action fields')
        check(action['scope']==session['scope'] and action['variant']==session['variant'] and action['need_id']==session['scope']['need_id'],'Action scope differs')
        check(action['model']==policy['model'] and action['action'] in ACTIONS,'Action/model outside Review scope')
        check(isinstance(action['args'],dict) and isinstance(action['request_key'],str) and bool(action['request_key']),'Invalid action binding')
        for key in ('input_tokens','output_tokens'):check(type(action[key]) is int and 0<=action[key]<=policy['input_token_cap' if key=='input_tokens' else 'output_token_cap'],'Token cap exceeded')
        row=db.execute('SELECT * FROM sessions WHERE id=?',(session_id,)).fetchone();check(row['state']=='ACTIVE','Session is terminal')
        binding=fingerprint([manifest,session_id,action]);request_id=fingerprint(['pilot-request',session_id,action['request_key']])
        prior=db.execute('SELECT * FROM attempts WHERE id=?',(request_id,)).fetchone()
        if prior:
            check(prior['binding']==binding,'Request key binding changed')
            check(prior['state']=='SUCCESS','Existing request cannot be resent')
            return json.loads(prior['receipt'])
        check(row['requests']<policy['max_requests'],'Request quota exceeded')
        fault_at(fault,'before_admission')
        reservation={key:action[key] for key in ('input_tokens','output_tokens')}
        db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?)',(request_id,session_id,action['request_key'],binding,'ADMITTED',json.dumps(reservation),None,json.dumps(action)))
        db.execute('UPDATE sessions SET requests=requests+1 WHERE id=?',(session_id,));db.commit()
        fault_at(fault,'after_admission')
        db.execute('UPDATE attempts SET state="SENDING" WHERE id=?',(request_id,));db.commit()
        fault_at(fault,'before_transport')
        payload={'request_id':request_id,'binding':binding,'session_id':session_id,'action':action}
        try:receipt=transport(payload)
        except BaseException:
            db.execute('UPDATE attempts SET state="UNKNOWN" WHERE id=?',(request_id,));db.commit();raise
        fault_at(fault,'after_transport')
        validate_receipt(receipt,request_id,binding,reservation)
        receipts=root/'receipts';receipts.mkdir(exist_ok=True);write(receipts/(request_id+'.json'),receipt)
        fault_at(fault,'after_receipt')
        db.execute('UPDATE attempts SET state=?,receipt=? WHERE id=?',('RECEIPT',json.dumps(receipt),request_id));db.commit()
        fault_at(fault,'before_commit')
        db.execute('UPDATE attempts SET state="SUCCESS" WHERE id=?',(request_id,))
        if action['action']=='conclude_search_query':db.execute('UPDATE sessions SET state="COMPLETE" WHERE id=?',(session_id,))
        db.commit();fault_at(fault,'after_commit');return receipt

def resume(root):
    root=Path(root)
    with registry(root) as db:
        verify(root,db)
        for row in db.execute("SELECT * FROM attempts WHERE state!='SUCCESS'").fetchall():
            path=root/'receipts'/(row['id']+'.json')
            if path.exists():
                receipt=read(path);validate_receipt(receipt,row['id'],row['binding'],json.loads(row['reservation']))
                action=json.loads(row['action'])
                session=next(s for s in read(root/'MANIFEST.json')['sessions'] if s['session_id']==row['session_id'])
                check(row['binding']==fingerprint([read(root/'MANIFEST.json'),row['session_id'],action]),'Recovered action binding differs')
                db.execute('UPDATE attempts SET state="SUCCESS",receipt=? WHERE id=?',(json.dumps(receipt),row['id']))
                if action['action']=='conclude_search_query':db.execute('UPDATE sessions SET state="COMPLETE" WHERE id=?',(row['session_id'],))
            else:db.execute('UPDATE attempts SET state="UNKNOWN" WHERE id=?',(row['id'],))
        db.commit()
    return status(root)

def status(root):
    with registry(root) as db:
        manifest=verify(root,db)
        return {'schema':'cm4-r32-pilot-status-v1','profile':'MOCK_ONLY','runtime_ready':False,'review_ready':False,'permission_grants':[],'prefix_accounting':manifest['prefix_accounting'],'sessions':[dict(r) for r in db.execute('SELECT * FROM sessions ORDER BY id')],'attempts':[dict(r) for r in db.execute('SELECT * FROM attempts ORDER BY id')],'stopped':db.execute('SELECT value FROM meta WHERE key="stopped"').fetchone()[0]=='true'}

def stop(root):
    with registry(root) as db:verify(root,db);db.execute('UPDATE meta SET value="true" WHERE key="stopped"');db.commit()
    return status(root)
