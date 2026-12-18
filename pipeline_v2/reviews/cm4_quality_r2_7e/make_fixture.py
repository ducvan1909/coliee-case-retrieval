"""Generate a synthetic legacy interruption. Never reads operational B2 data."""
import argparse,base64,hashlib,hmac,json,os,shutil,sqlite3,subprocess,sys,types,uuid
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_7c1.mock_b2 import create
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,costs,logical_id,text_hash
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport,durable
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import old_signature,file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.reconciliation_proof import request_id
HERE=Path(__file__).parent
LEGACY='015320c97da5db8afffd6f503ea78fed656d6b94'
INTERRUPTED='4266aac9d0fc42a1aabe0a30dd512143'

def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(json.dumps(value,ensure_ascii=False,indent=2).encode()+b'\n')

def legacy_identity(bundle):
    names=('__init__','__main__','cli','contracts','engine','evaluation','importer','transport')
    code={name+'.py':hashlib.sha256(subprocess.check_output(['git','show',LEGACY+':pipeline_v2/experiments/cm4_controlled_rerank/'+name+'.py'],cwd=ROOT)).hexdigest() for name in names}
    from pipeline_v2.experiments.cm4_controlled_rerank.engine import REUSED_SOURCE_PATHS
    reused={name:hashlib.sha256(subprocess.check_output(['git','show',LEGACY+':'+name],cwd=ROOT)).hexdigest() for name in REUSED_SOURCE_PATHS}
    return dict(bundle=fingerprint(bundle),version=bundle['version'],branch='codex/retrieval-quality',commit=LEGACY,code=code,reused_sources=reused)

def vector_group(arms,padded,raw):
    pair_count=sum(len(a['documents']) for a in arms);height,remainder=divmod(padded,pair_count)
    batches=[]
    for arm in arms:
        arm['pair_tokens']=[height]*len(arm['documents'])
        for start in range(0,len(arm['documents']),8):batches.append((arm,start,min(8,len(arm['documents'])-start)))
    if remainder:
        arm,start,size=next(b for b in batches if b[2]==1)
        arm['pair_tokens'][start]+=remainder
    assert max(max(a['pair_tokens']) for a in arms)<=8192
    reduction=padded-raw
    for arm,start,size in batches:
        for index in range(start+1,start+size):
            delta=min(reduction,arm['pair_tokens'][index]-1)
            arm['pair_tokens'][index]-=delta;reduction-=delta
    assert reduction==0
    assert sum(costs(a)['tokens'] for a in arms)==padded
    assert sum(sum(a['pair_tokens']) for a in arms)==raw

def bundle_fixture():
    bundle,_=create(read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c1/B2_BLUEPRINT.json'))
    for index,arm in enumerate(bundle['arms']):
        arm['query']+=' for synthetic legal paragraph '+str(index//3)
        arm['query_sha256']=text_hash(arm['query'])
    groups={};physical=[]
    for arm in bundle['arms']:
        key=old_signature(arm,bundle);groups.setdefault(key,[]).append(arm)
        if len(groups[key])==1:physical.append(arm)
    vector_group(physical[:100],3891263,2824552)
    vector_group(physical[100:101],39735,25000)
    vector_group(physical[101:],965537,600000)
    # Copy each representative vector to its alias targets without changing source order.
    for values in groups.values():
        for arm in values[1:]:arm['pair_tokens']=deepcopy(values[0]['pair_tokens'])
    totals={key:sum(costs(a)[key] for a in physical) for key in ('requests','pairs','batches','tokens','attempts','retries')}
    assert totals==dict(requests=124,pairs=9437,batches=1240,tokens=4896535,attempts=124,retries=0)
    bundle['budget'].update(totals)
    bundle['mock_plan']={logical_id(arm,bundle['scorer']):{'scores':scores(arm)} for arm in bundle['arms']}
    return bundle,physical

def scores(arm):
    return [int(hashlib.sha256((arm['query']+'|'+str(index)).encode()).hexdigest()[:8],16)/0xffffffff for index in range(len(arm['documents']))]

class FixtureTransport(MockTransport):
    def __init__(self,backend,phase=None):super().__init__({});self.backend=Path(backend);self.phase=phase;self.count=0
    def submit(self,arm,logical,attempt,directory,scorer):
        self.count+=1;cut=self.phase and self.count==101
        request=request_id(arm,scorer);call='mock-call-'+attempt
        if cut and self.phase=='before-admission':os._exit(91)
        nested=directory/'client'/request
        durable(nested/'admission.json',dict(request_id=request,function_id=scorer['function_id'],model=scorer['model'],revision=scorer['revision'],pair_count=len(arm['documents'])))
        if cut and self.phase=='after-admission':os._exit(92)
        receipt=dict(logical_id=logical,attempt_id=attempt,mode='mock',request_id=request,call_id=call,
            scores=scores(arm),pair_tokens=arm['pair_tokens'],model=scorer['model'],revision=scorer['revision'],
            input_tokens=sum(arm['pair_tokens']),output_tokens=0,padded_input_tokens=costs(arm)['tokens'],
            cost_usd=None,inference_seconds=None,startup_seconds=None,gpu='MOCK L4')
        durable(self.backend/(attempt+'.json'),receipt)
        if cut and self.phase=='after-spawn':os._exit(93)
        submission=dict(logical_id=logical,attempt_id=attempt,request_id=request,call_id=call)
        durable(nested/'submission.json',submission);durable(directory/'submission.json',submission)
        if cut and self.phase=='after-submission':os._exit(95)
        durable(nested/'result.json',receipt);durable(directory/'raw_receipt.json',receipt)
        if cut and self.phase=='after-receipt':os._exit(94)
        return receipt

def driver(parent,backend,phase,identity_path):
    text=subprocess.check_output(['git','show',LEGACY+':pipeline_v2/experiments/cm4_controlled_rerank/engine.py'],cwd=ROOT).decode()
    module=types.ModuleType('legacy_fixture_engine');module.__package__='pipeline_v2.experiments.cm4_controlled_rerank'
    module.__file__=str(ROOT/'pipeline_v2/experiments/cm4_controlled_rerank/engine.py')
    exec(compile(text,'git-015320c-engine.py','exec'),module.__dict__)
    module.identity=lambda bundle:read(identity_path)
    index=0
    def next_uuid():
        nonlocal index;index+=1
        return uuid.UUID(hex=INTERRUPTED if index==101 else f'{index:032x}')
    module.uuid=types.SimpleNamespace(uuid4=next_uuid)
    module.execute(read(parent/'bundle.json'),parent/'measurement',transport=FixtureTransport(backend,phase))

def sign(payload,key):
    raw=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    return dict(issuer='MOCK_WITNESS',payload=payload,signature=base64.b64encode(hmac.new(key,raw,hashlib.sha256).digest()).decode())

def create_fixture(out,phase='before-admission'):
    out=Path(out).resolve()
    if len(str(out))>100:raise ValueError('Use a short fresh local fixture path to avoid Windows MAX_PATH')
    if out.exists():raise FileExistsError('Fresh synthetic output required')
    parent=out/'parent';parent.mkdir(parents=True)
    bundle,physical=bundle_fixture();write(parent/'bundle.json',bundle)
    identity=legacy_identity(bundle);write(out/'legacy_identity.json',identity)
    backend=out/'backend'
    result=subprocess.run([sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),'--driver','--output-dir',str(out),'--phase',phase],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode in (91,92,93,94,95),(result.returncode,result.stdout,result.stderr)
    # Do not open/checkpoint the parent DB: audit alone opens a temporary copy.
    files=file_inventory(parent);scopes=[]
    for arm in bundle['arms'][::3]:scopes.append({k:arm[k] for k in ('run_id','query_case_id','search_query_id','need_id')})
    write(out/'inventory.json',{'scopes':scopes})
    inventory_sha=hashlib.sha256((out/'inventory.json').read_bytes()).hexdigest()
    capture=dict(parent_commit=LEGACY,files=files,parent_digest=fingerprint(files),bundle='bundle.json',measurement='measurement',inventory_sha256=inventory_sha)
    write(out/'capture.json',capture)
    key=b'MOCK_ONLY_INDEPENDENT_WITNESS_NOT_FOR_REAL'
    keypath=out/'trust/mock.key';keypath.parent.mkdir();keypath.write_bytes(key)
    backend_identity=dict(workspace='MOCK_WORKSPACE',app=bundle['scorer']['app_name'],function_id=bundle['scorer']['function_id'],revision=bundle['scorer']['revision'])
    issuer=dict(algorithm='HMAC-SHA256',key_path=str(keypath),key_sha256=hashlib.sha256(key).hexdigest(),kinds=['CAPTURE_INTEGRITY','BEFORE_SPAWN','BACKEND_NEGATIVE','COLLECT_CALL'],mode='mock')
    policy=dict(capture_sha256=hashlib.sha256((out/'capture.json').read_bytes()).hexdigest(),inventory_sha256=inventory_sha,
        bundle_sha256=hashlib.sha256((parent/'bundle.json').read_bytes()).hexdigest(),parent_commit=LEGACY,
        scorer=bundle['scorer'],mode='mock',registry_root=str(out/'registry'),backend=backend_identity,
        issuers={'MOCK_WITNESS':issuer},legacy_code=identity['code'],legacy_reused_sources=identity['reused_sources'],
        backend_auth_scope='MOCK_COMPLETE_APP_FUNCTION_HISTORY',
        expected_counts=dict(success=100,aliases=23,unresolved=1,pending=29),
        dispatch_audit_sha256=hashlib.sha256((HERE/'DISPATCH_AUDIT.json').read_bytes()).hexdigest(),
        dispatch_window=dict(start_utc='2026-01-01T00:00:00Z',end_utc='2026-01-01T00:01:00Z',max_clock_skew_seconds=5))
    write(out/'policy.json',policy)
    parent_key=fingerprint([LEGACY,policy['bundle_sha256'],inventory_sha])
    logical=logical_id(physical[100],bundle['scorer'])
    common=dict(parent_digest=capture['parent_digest'],parent_key=parent_key,attempt_id=INTERRUPTED,logical_id=logical,
        request_id=request_id(physical[100],bundle['scorer']),backend=backend_identity,mode='mock',policy_sha256=hashlib.sha256((out/'policy.json').read_bytes()).hexdigest())
    capture_records=dict(writer_stop_id='MOCK_PROCESS_STOP',storage_epoch='MOCK_EPOCH',rollback_source='MOCK_FILESYSTEM_WITNESS',
        rollback_start_event='MOCK_CAPTURE_START',rollback_end_event='MOCK_CAPTURE_END',rollback_result='NO_ROLLBACK',
        files_digest=fingerprint(files),wal_inventory={k:v for k,v in files.items() if k.endswith(('-wal','-shm'))})
    cap=sign(dict(common,kind='CAPTURE_INTEGRITY',records=capture_records),key)
    before=dict(monitor_source='MOCK_OUT_OF_PROCESS_MONITOR',stop_event_id='MOCK_STOP_101',process_identity='MOCK_PROCESS_1',
        dispatch_audit_sha256=policy['dispatch_audit_sha256'],stop_timestamp_utc='2026-01-01T00:00:30Z',
        phase='AFTER_ADMISSION_BEFORE_SPAWN' if phase=='after-admission' else 'BEFORE_ADMISSION')
    write(out/'proof_unsent.json',dict(capture=cap,resolution=sign(dict(common,kind='BEFORE_SPAWN',records=before),key)))
    call=dict(call_id='mock-call-'+INTERRUPTED,backend_locator='MOCK_BACKEND_EXPORT',request_confirmation_id='MOCK_SIGNED_REQUEST_CONFIRMATION')
    server_file=backend/(INTERRUPTED+'.json')
    if server_file.exists():call['local_receipt_sha256']=hashlib.sha256(server_file.read_bytes()).hexdigest()
    write(out/'proof_collect.json',dict(capture=cap,resolution=sign(dict(common,kind='COLLECT_CALL',records=call),key)))
    write(out/'proof_negative.json',negative_packet(out,cap,key))
    for variant,proof in [('unknown',None),('unsent',str(out/'proof_unsent.json')),('collect',str(out/'proof_collect.json')),('negative',str(out/'proof_negative.json'))]:
        write(out/('config_'+variant+'.json'),dict(snapshot=str(parent),capture=str(out/'capture.json'),inventory=str(out/'inventory.json'),policy=str(out/'policy.json'),proof=proof))
    return dict(fixture_only=True,phase=phase,parent_digest=capture['parent_digest'],expected_counts=policy['expected_counts'],expected_total_padded_tokens=4896535,parent_bytes_untouched=True)



def negative_packet(root,capture,key):
    controls=[]
    for path in sorted((Path(root)/'backend').glob('*.json')):
        receipt=read(path)
        controls.append({'call_id':receipt['call_id'],'request_id':receipt['request_id']})
    pages=[]
    for start in range(0,len(controls),50):
        pages.append({'cursor':None if start==0 else 'mock-page-'+str(start//50+1),
            'next_cursor':None if start+50>=len(controls) else 'mock-page-'+str(start//50+2),
            'calls':controls[start:start+50]})
    common={k:v for k,v in capture['payload'].items() if k not in ('kind','records')}
    records=dict(export_source='MOCK_BACKEND_EXPORT',start_utc='2025-12-31T23:59:50Z',
        end_utc='2026-01-01T00:01:10Z',retention_start_utc='2025-12-01T00:00:00Z',
        clock_skew_bound='MOCK_CLOCK_MONITOR_5_SECONDS',clock_skew_seconds=5,
        auth_scope=read(Path(root)/'policy.json')['backend_auth_scope'],pagination_root='MOCK_ROOT',
        pages=pages,window_relation='COVERS_DISPATCH_TO_CONFIRMED_STOP_WITH_SKEW')
    return dict(capture=capture,resolution=sign(dict(common,kind='BACKEND_NEGATIVE',records=records),key))

def clone_fixture(source,target):
    """Clone only synthetic fixture authority; never use this on real state."""
    source,target=Path(source).resolve(),Path(target).resolve()
    if target.exists():raise FileExistsError('Fresh mock clone required')
    bundle=read(source/'parent/bundle.json')
    if bundle['mode']!='mock' or bundle['scorer']['function_id']!='MOCK_ONLY_NO_REMOTE_FUNCTION':
        raise ValueError('Only the synthetic mock authority may be cloned')
    target.mkdir(parents=True)
    for name in ('parent','backend','trust'):
        if (source/name).exists():shutil.copytree(source/name,target/name)
    for name in ('capture.json','inventory.json','legacy_identity.json','proof_unsent.json','proof_collect.json'):
        shutil.copyfile(source/name,target/name)
    policy=read(source/'policy.json');policy['registry_root']=str(target/'registry');policy['backend_auth_scope']='MOCK_COMPLETE_APP_FUNCTION_HISTORY'
    policy['issuers']['MOCK_WITNESS']['key_path']=str(target/'trust/mock.key')
    write(target/'policy.json',policy)
    # A new MOCK authority is intentional in isolated tests. Real packets never
    # get this re-signing capability; policy changes invalidate their signatures.
    key=(target/'trust/mock.key').read_bytes()
    for name in ('proof_unsent.json','proof_collect.json'):
        packet=read(target/name)
        for section in ('capture','resolution'):
            payload=packet[section]['payload']
            payload['policy_sha256']=hashlib.sha256((target/'policy.json').read_bytes()).hexdigest()
            packet[section]=sign(payload,key)
        write(target/name,packet)
    cap=read(target/'proof_unsent.json')['capture']
    write(target/'proof_negative.json',negative_packet(target,cap,key))
    for mode,proof in [('unknown',None),('unsent',str(target/'proof_unsent.json')),('collect',str(target/'proof_collect.json')),('negative',str(target/'proof_negative.json'))]:
        write(target/('config_'+mode+'.json'),dict(snapshot=str(target/'parent'),capture=str(target/'capture.json'),
            inventory=str(target/'inventory.json'),policy=str(target/'policy.json'),proof=proof))
    return target

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--phase',choices=['before-admission','after-admission','after-spawn','after-submission','after-receipt'],default='before-admission');p.add_argument('--driver',action='store_true');a=p.parse_args()
    if a.driver:driver(a.output_dir/'parent',a.output_dir/'backend',a.phase,a.output_dir/'legacy_identity.json')
    else:print(json.dumps(create_fixture(a.output_dir,a.phase),indent=2))
