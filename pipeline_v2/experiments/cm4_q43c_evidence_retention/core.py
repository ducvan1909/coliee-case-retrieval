"""Isolated native reconstruction; no operational controller entry points."""
import json,hashlib,subprocess,tarfile,io,shutil,sys,sqlite3
from pathlib import Path
from pipeline_v2.experiments.cm4_q43_targeted_read.core import execute
from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
def verify_prefix(prior,admission,records):
    cutoff=admission['seq']
    if type(cutoff)is not int or cutoff<1:raise ValueError('Invalid admission cutoff')
    preceding=[v for v in records if v['seq']<cutoff]
    admitted=[v for v in records if v['seq']==cutoff]
    if prior['events']!=preceding or len(admitted)!=1 or admitted[0]!=admission:raise ValueError('Prefix/admission differs from frozen ledger')
    return True

def probe(spec):
    result={'classification':'OFFLINE_NATIVE_PROBE','layers':{},'input_hashes':{},'blockers':[],'harness_code_binding':{p.name:sha(p) for p in Path(__file__).parent.glob('*.py')}}
    if spec.get('historical_revision')!='a4544ef':raise ValueError('Unapproved reference revision')
    if spec.get('attempt_id') is None or spec.get('session_id') is None:
        result['layers']['native_state']='NOT_APPLICABLE_SYNTHETIC_FIXTURE';return result
    root=Path(spec['pilot_root']).resolve();attempt=root/'attempts'/spec['attempt_id'];session=root/'sessions'/spec['session_id']
    if attempt.parent!=root/'attempts' or session.parent!=root/'sessions':raise ValueError('Invalid source IDs')
    for p in [attempt/n for n in ('prepared.json','admission.json','prior_events.json')]+[session/n for n in ('PLAN.json','mapping.json','observation.json')]:
        if not p.is_file():result['blockers'].append('MISSING:'+str(p))
        else:result['input_hashes'][str(p)]=sha(p)
    if result['blockers']:return result
    locked_raw=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'])
    if hashlib.sha256(locked_raw).hexdigest()!='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004':raise ValueError('Locked outputs changed')
    locked=json.loads(locked_raw);database=session/'native/events.sqlite3'
    expected=[h for path,h in locked['input_hashes'].items() if Path(path).resolve()==database.resolve()]
    if len(expected)!=1 or sha(database)!=expected[0]:raise ValueError('Frozen native database digest differs')
    result['input_hashes'][str(database)]=expected[0]
    admission=read(attempt/'admission.json');prior=read(attempt/'prior_events.json')
    connection=sqlite3.connect(database.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:records=[dict(json.loads(record),seq=seq) for seq,record in connection.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq',(admission['seq'],))]
    finally:connection.close()
    verify_prefix(prior,admission,records);result['layers']['prefix_authenticity']='VERIFIED_FROZEN_DATABASE'
    prepared=read(attempt/'prepared.json');pins=prepared['manifest']['code_binding'];view=Path(spec['runtime_code_root']).resolve();assets=Path(spec['assets_root']).resolve()
    wrong=[]
    for name,expected in pins.items():
        for base in (view,assets):
            p=(base/name).resolve()
            if not p.is_relative_to(base) or not p.is_file() or sha(p)!=expected:wrong.append(str(p))
            else:result['input_hashes'][str(p)]=expected
    result['layers']['snapshot_code']='VERIFIED' if not wrong else 'UNKNOWN'
    result['blockers'].extend('CODE_MISMATCH:'+p for p in wrong)
    origins={name:str(view/name) for name in pins}
    for name,expected in read(session/'PLAN.json')['manifest']['code'].items():
        path=(assets/name).resolve()
        if not path.is_relative_to(assets) or not path.is_file() or sha(path)!=expected:result['blockers'].append('PLAN_CODE_MISMATCH:'+str(path));continue
        if name in pins and pins[name]!=expected:result['blockers'].append('PLAN_SNAPSHOT_CODE_CONFLICT:'+name);continue
        pins[name]=expected;origins[name]=str(path);result['input_hashes'][str(path)]=expected
    result['source_revision']=prepared['manifest']['source_revision'];result['code_binding']=pins;result['code_origins']=origins
    result['tokenizer_dir']=str(Path(spec['tokenizer_dir']).resolve())
    return result

def run(spec):
    if spec.get('arm','B_Q43B') not in ('A_ORIGINAL','B_Q43B','C_RETAIN','D_REUSE'):raise ValueError('Unknown experimental arm')
    info=probe(spec);request=read(spec['q43_request_path']);sources=load_sources(spec['q43_sources_path']);locator=execute(request,sources)
    from pipeline_v2.experiments.cm4_q43b_native_read.ownership import locate_owned
    owned=locate_owned(request,sources)
    result={'classification':'Q43C_EXPERIMENTAL_RETENTION_NATIVE_HTTP_MOCK','probe':info,'q43_control':locator,'q43b_locator':owned,'native':{'status':'UNKNOWN'},'provider_inference_requests':0,'runtime_authority':False}
    if info['blockers']:return result
    if info['layers'].get('native_state')=='NOT_APPLICABLE_SYNTHETIC_FIXTURE':
        result['native']['status']='NOT_APPLICABLE_SYNTHETIC_FIXTURE';return result
    if spec.get('arm','B_Q43B') in ('A_ORIGINAL','D_REUSE'):
        from .retention import reuse_check
        from .coverage import compare
        fixture=Path(spec['fixture_root']).resolve();allowed=Path(__file__).resolve().parent/'local'
        if not fixture.is_relative_to(allowed) or fixture.exists():raise ValueError('Fixture root must be new inside package/local')
        directory=fixture/'native_fixture';directory.mkdir(parents=True)
        attempt=Path(spec['pilot_root'])/'attempts'/spec['attempt_id'];prepared=read(attempt/'prepared.json');admission=read(attempt/'admission.json')
        canonical=lambda value:hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()
        admitted_payload=json.loads(admission['payload']) if isinstance(admission['payload'],str) else admission['payload']
        if prepared['payload']!=admitted_payload or canonical(prepared['manifest'])!=admission['cm_manifest_sha256'] or canonical(prepared['payload'])!=prepared['manifest']['payload_sha256'] or prepared['input_tokens']!=admission['admitted_input_tokens']:raise ValueError('Frozen prepared artifact does not bind authenticated admission')
        shutil.copyfile(attempt/'prepared.json',directory/'BASELINE_PREPARED.json')
        observed=admission['admitted_input_tokens']
        result['native']=dict(status='A_ORIGINAL_OBSERVED_FROZEN_REQUEST',exact_fitter='NOT_RECOMPUTED_SHARED_WITH_B_NATIVE_PARITY',baseline_input_tokens=observed,http_mock_calls=0,real_network_calls=0,additional_requests=0,input_token_total_read_plus_next=observed,input_token_delta_vs_original_one_request=0,old_source_bytes_lost=0,old_refs_lost=[],delivery='OBSERVED_FROZEN_REQUEST_NOT_NEW_DELIVERY',cite_authority='UNKNOWN_FINAL_GATE_NOT_REPLAYED',baseline_payload_sha256=prepared['manifest']['payload_sha256'],retention_arm=spec['arm'])
        if spec['arm']=='D_REUSE':
            target=(locator.get('host_target') or {}).get('actual_delivery_span')
            if target is None and owned.get('targets'):target=owned['targets'][0]
            decision=reuse_check(prepared,dict(case_id=request['source']['case_id'],source_hash=request['source']['source_hash'],span_bytes=target),compare) if target else dict(available=False,reason='UNKNOWN_TARGET')
            result['native']['direct_reuse']=decision;result['native']['status']='D_REUSE_AVAILABLE_ORIGINAL_REQUEST' if decision['available'] else 'D_REUSE_NOT_AVAILABLE_NO_EXTRA_HTTP'
        result['source_unchanged']=all(sha(path)==expected for path,expected in info['input_hashes'].items())
        if not result['source_unchanged']:raise ValueError('Read-only source changed')
        write(fixture/'RESULT.json',result);return result
    if locator['stages']['AUTHORIZED']!='AUTHORIZED_CONTEXT_WINDOW_ONLY':
        admission=read(Path(spec['pilot_root'])/'attempts'/spec['attempt_id']/'admission.json')
        result['native']={'status':'NOT_ATTEMPTED_NO_AUTHORIZED_OFFER','observed_input_tokens':admission['admitted_input_tokens'],'token_scope':'OBSERVED_FROZEN_ADMISSION_NOT_NATIVE_RECOMPUTE','http_mock_calls':0,'extra_text_bytes':0,'delivery':'NOT_ATTEMPTED','cite_authority':'UNKNOWN'}
        result['source_unchanged']=all(sha(p)==h for p,h in info['input_hashes'].items());return result
    fixture=Path(spec['fixture_root']).resolve();allowed=Path(__file__).resolve().parent/'local'
    if not fixture.is_relative_to(allowed) or fixture.exists():raise ValueError('Fixture root must be new inside package/local')
    fixture.mkdir(parents=True);code=fixture/'code';code.mkdir()
    raw=subprocess.check_output(['git','archive',spec['historical_revision'],'pipeline_v2'])
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            if member.isfile() and (member.name.endswith('.py') or member.name.startswith('pipeline_v2/configs/')):
                target=code/member.name
                if not target.resolve().is_relative_to(code):raise ValueError('Unsafe archive path')
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(member).read())
    for name,expected in info['code_binding'].items():
        target=code/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(info['code_origins'][name],target)
        if sha(target)!=expected:raise ValueError('Extracted snapshot code drift')
    worker_spec=dict(spec,expected_offered_span=(locator.get('host_target') or {}).get('actual_delivery_span'),code_view=str(code),locator_authorized=locator['stages']['AUTHORIZED']=='AUTHORIZED_CONTEXT_WINDOW_ONLY')
    if worker_spec['locator_authorized']:worker_spec['read_action']={'action':locator['host_target']['tool'],'args':{'target_ref':locator['host_target']['target_ref']}}
    write(fixture/'SPEC.json',worker_spec)
    command=[sys.executable,'-B',str(Path(__file__).with_name('worker.py')),str(fixture/'SPEC.json'),str(fixture/'NATIVE.json')]
    try:completed=subprocess.run(command,cwd=code,capture_output=True,text=True,timeout=600)
    except subprocess.TimeoutExpired:
        result['native']={'status':'UNKNOWN_NATIVE_INITIALIZATION_TIMEOUT','progress':read(fixture/'PROGRESS.json') if (fixture/'PROGRESS.json').exists() else None}
        result['source_unchanged']=all(sha(p)==h for p,h in info['input_hashes'].items())
        if not result['source_unchanged']:raise ValueError('Read-only input changed during timeout')
        write(fixture/'RESULT.json',result);return result
    if (fixture/'NATIVE.json').exists():result['native']=read(fixture/'NATIVE.json')
    else:result['native']={'status':'UNKNOWN_WORKER_FAILED','returncode':completed.returncode,'stderr':completed.stderr[-4000:]}
    for p,h in info['input_hashes'].items():
        if sha(p)!=h:raise ValueError('Read-only input changed')
    result['source_unchanged']=True;write(fixture/'RESULT.json',result);return result
