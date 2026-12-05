"""Pinned successor for a proved handle-pin failure before provider spawn.

The old admitted reservation and both failed invocation fences remain intact.
Only the exact sealed two-generation prefix is accepted; no general unknown
admission recovery or resend is authorized by this service.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,read_json
from . import matched_service as base,matched_retry_service as prior

VERSION='cm4-matched-pin-pre-spawn-retry-v1'
STAGE='retrieval-compare-pin-retry'
RUN='cpu-matched-053591-pins-20261203-01'
OLD_CALL='fc-01M8XPND3K5H2JD9SQ20AKEK5B'
OLD_MANIFEST='acaddd3b2bd5a1c548d6b97a95f171d8bf55c933854e6a3ce37ca3a61149f375'
OLD_TASK='ta-01M8XPNDZB4KSMJM1R3V0G1E4R'
FAILURE='failure-diagnostics/de99de60febe4747bc6f96e4ae6f7443/failure.json'
GRANT_KEY='matched-pin-pre-spawn-once:'+OLD_CALL
OLD_OWNER=prior.OLD_OWNER
ADMISSION='work/rpc/calls/3918b810a0c4ef92/admission.json'
OLD_IDS={'embedding':'fu-kux9tS4zahyx6OgQXrhfN5','reranker':'fu-iyM7JdEhLXeZ7H2d7LqDN9'}
OLD_PROVIDER_SHA='50caf77c0c58f0f2f03e2f6380b122e09993bd9262c79d6a815bbacd2a9f359b'
GENERATION_PINS=('e27715ae478c3e4d317d9f260c6134ff68e1b52ac9360b90674f700d9dba43a2',
                 'f55d3f4eaa6e02bc50fd493a507e81ae6c4fe8a1e61dccd09708441ae896e132')


def launch(manifest_sha):
    value=base.launch(manifest_sha)
    value.update(version=VERSION,target_run_id=RUN,allowance_reset=False,
                 predecessor={'call_id':OLD_CALL,'run_id':prior.RUN,'manifest_sha256':OLD_MANIFEST,
                              'checkpoint_count':2,'admission_path':ADMISSION,
                              'reservation_retained':True,'failure_path':FAILURE})
    return value


def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile
    runtime_profile.validate(config.get('runtime_profile'),runtime_profile.apply({}))
    if config!=launch(manifest_sha) or run_id!=RUN or type(config['max_new_controller_calls'])is not int:
        raise ValueError('Exact pin-mismatch successor scope required')
    if config['allowance_reset']is not False or any(config[k]is not True for k in (
            'allow_provider_execution','allow_materialization','matched_retrieval_authorized')):
        raise ValueError('No allowance reset or implicit provider authorization')
    return config


def verify_state(snapshot):
    """Verify raw sealed chain/blobs and exact admitted-but-not-submitted state."""
    generations=snapshot['generations'];blobs=snapshot['blobs']
    if len(generations)!=2:raise RuntimeError('Pin retry requires exactly the two acknowledged generations')
    previous=None;files={};used=set()
    for ordinal,row in enumerate(generations,1):
        raw=bytes.fromhex(row['raw_hex']);h=sha256(raw).hexdigest()
        if row['seal']!=h or h!=GENERATION_PINS[ordinal-1]:
            raise RuntimeError('Predecessor generation seal/observed hash differs')
        value=json.loads(raw)
        if (value['version']!='cm4-cloud-checkpoint-delta-v1' or value['ordinal']!=ordinal
                or value['parent_sha256']!=previous or value['binding']!={'run_id':prior.RUN,'bundle_sha256':OLD_MANIFEST}
                or value.get('immutable_references')!=[] or value.get('stores') or value.get('tails')
                or value.get('store_snapshots')):
            raise RuntimeError('Predecessor checkpoint chain/schema changed')
        if value['kind']!=('base' if ordinal==1 else 'delta') or value['reason']!=('matched_plan_before_provider' if ordinal==1 else 'helper_admitted'):
            raise RuntimeError('Predecessor checkpoint reason changed')
        files.update(value['files']);previous=h
    wanted={'work/plan.json','work/plan.json.sha256','work/survey.json','work/survey.json.sha256',
            ADMISSION,ADMISSION+'.sha256'}
    if set(files)!=wanted:raise RuntimeError('Predecessor contains extra correctness/provider state')
    rawfiles={}
    for name,record in files.items():
        raw=bytes.fromhex(blobs[record['sha256']]);used.add(record['sha256'])
        if len(raw)!=record['bytes'] or sha256(raw).hexdigest()!=record['sha256']:
            raise RuntimeError('Predecessor blob SHA/size changed')
        rawfiles[name]=raw
    if set(blobs)!=used:raise RuntimeError('Predecessor blob inventory contains unaccounted state')
    for name in ('work/plan.json','work/survey.json',ADMISSION):
        if rawfiles[name+'.sha256'].decode().strip()!=sha256(rawfiles[name]).hexdigest():
            raise RuntimeError('Predecessor artifact seal changed')
    plan=json.loads(rawfiles['work/plan.json']);survey=json.loads(rawfiles['work/survey.json'])
    if (plan['version']!='cm4-matched-retrieval-v1' or plan['query_case']!='053591.txt'
            or plan['controller_requests']!=0 or plan['survey_sha256']!=fingerprint(survey)):
        raise RuntimeError('Predecessor plan/survey changed')
    for component,old_id in OLD_IDS.items():
        if plan['bindings'][component]['function_id']!=old_id:
            raise RuntimeError('Predecessor did not fail with the old account pins')
    admission=json.loads(rawfiles[ADMISSION]);payload=admission['payload']
    expected={'texts':payload.get('texts'),'kind':'query','binding':plan['bindings']['embedding']}
    key=fingerprint(['matched-embedding',expected])
    branches={b['query']:b for item in plan['items'] for b in item['branches'].values()}
    if (payload!=expected or admission['component']!='embedding' or admission['request_id']!=key
            or not key.startswith('3918b810a0c4ef92') or admission['payload_sha256']!=fingerprint(payload)
            or not isinstance(payload['texts'],list) or len(payload['texts'])!=1
            or payload['texts'][0]not in branches
            or admission['reservation']!={'input_tokens':branches[payload['texts'][0]]['input_tokens'],'logical_items':1}):
        raise RuntimeError('Predecessor helper admission is not the exact first pinned request')
    # The frozen provider source must be the reviewed implementation that raises
    # from handle() before the submit expression reaches .spawn().
    provider='pipeline_v2/experiments/cm4_modal_runtime/compute/providers.py'
    # Source is provided by the old sealed package's declared bytes, not current
    # provider code (which now has explicit target/environment handling).
    code=bytes.fromhex(snapshot['provider_source_hex'])
    if sha256(code).hexdigest()!=OLD_PROVIDER_SHA or plan['code'][provider]!=OLD_PROVIDER_SHA:
        raise RuntimeError('Old provider source pin differs')
    if (b"raise HarnessError('Embedding function pin mismatch')" not in code
            or b"def submit(self,payload):return self.handle().spawn(payload['texts'],'query')" not in code):
        raise RuntimeError('Pre-spawn provider control flow differs')
    failure=snapshot['failure']
    if (failure.get('error_type')!='HarnessError' or failure.get('message')!='Embedding function pin mismatch'
            or failure.get('correctness_checkpoint_written')is not False
            or failure.get('resubmission_authorized')is not False
            or failure.get('last_acknowledged_checkpoint')!={'ordinal':2,'sha256':previous}):
        raise RuntimeError('Predecessor failure is not the acknowledged handle-pin failure')
    allowed={f'generations/{i:020d}.{ext}'for i in (1,2) for ext in ('json','sha256')}
    allowed|={'blobs/'+h for h in blobs}|{FAILURE,FAILURE.rsplit('/',1)[0]+'/qdrant-tail.log'}
    if set(snapshot['paths'])!=allowed:raise RuntimeError('Unaccounted predecessor files or provider receipt')
    return {'tip':{'ordinal':2,'sha256':previous},'admission_sha256':sha256(rawfiles[ADMISSION]).hexdigest(),
            'admission_reservation':admission['reservation'],'admission_preserved':True,
            'provider_spawn_proven_not_reached':True,'old_provider_calls':0}


def local_state(root):
    directory=contained(root,'runs/'+prior.RUN);paths=sorted(p.relative_to(directory).as_posix()for p in directory.rglob('*')if p.is_file())
    if any(p.is_symlink()for p in directory.rglob('*')):raise RuntimeError('Symlink predecessor state')
    gens=[];blobs={}
    for i in (1,2):
        name=f'generations/{i:020d}'
        raw=contained(directory,name+'.json').read_bytes();gens.append({'raw_hex':raw.hex(),'seal':contained(directory,name+'.sha256').read_text().strip()})
        for record in json.loads(raw)['files'].values():blobs[record['sha256']]=contained(directory,'blobs/'+record['sha256']).read_bytes().hex()
    # The helper source is deployed in the old bundle, which is immutable.
    source=Path('/inputs/bundles')/OLD_MANIFEST[:24]/'overlay.tar'
    import tarfile
    with tarfile.open(source) as archive:
        provider=archive.extractfile('pipeline_v2/experiments/cm4_modal_runtime/compute/providers.py').read()
    return {'paths':paths,'generations':gens,'blobs':blobs,'failure':read_json(contained(directory,FAILURE)),
            'provider_source_hex':provider.hex()}


def inspect_predecessor(config,owners,state_root=None,current_invocation=None,*,load_state=None,load_graph=None,
                        inspect_task=None,target_absent=None,original_inspector=None):
    validate_config(config,config['manifest_sha256'],RUN)
    completed=(current_invocation is not None and owners.get(GRANT_KEY+':terminal')=={
        'manifest_sha256':config['manifest_sha256'],'run_id':RUN,'status':'complete'})
    if completed:
        worker_restart.validate_identity(current_invocation)
        frozen=(owners.get(GRANT_KEY)or{}).get('worker_restart',{})
        if (frozen.get('function_call_id')!=current_invocation['function_call_id']
                or frozen.get('config_sha256')!=sha256(encoded(config)).hexdigest()
                or worker_restart.stable_input_id(frozen.get('input_id'))!=worker_restart.stable_input_id(current_invocation['input_id'])):
            raise RuntimeError('Completed pin successor belongs to another invocation')
    original=(original_inspector or prior.inspect_predecessor)(prior.launch(OLD_MANIFEST),owners,state_root,
                          current_invocation=current_invocation,check_target=False,require_live_owner=not completed)
    if not completed and owners.get('global-cpu-owner')!=OLD_OWNER:raise RuntimeError('Retained original T1 owner changed')
    grant=owners.get(prior.GRANT_KEY)
    expected={'version':prior.VERSION,'run_id':prior.RUN,'manifest_sha256':OLD_MANIFEST,'owner':OLD_OWNER,
              'retained_predecessor':prior.predecessor(),'predecessor_evidence_sha256':fingerprint(original),
              'controller_requests':0,'helper_allowance':base.launch(OLD_MANIFEST)['runtime_profile']['helper_allowance'],
              'allowance_reset':False}
    if not isinstance(grant,dict) or set(grant)!=set(expected)|{'worker_restart'} or any(grant[k]!=v for k,v in expected.items()):
        raise RuntimeError('First retry grant/evidence changed')
    frozen=grant['worker_restart']
    if (frozen.get('function_call_id')!=OLD_CALL or frozen.get('initial_task_id')!=OLD_TASK
            or frozen.get('config_sha256')!=sha256(encoded(prior.launch(OLD_MANIFEST))).hexdigest()):
        raise RuntimeError('First retry input/config binding changed')
    task=OLD_TASK;tasks={}
    while True:
        if task in tasks:raise RuntimeError('First retry task cycle')
        info=(inspect_task or worker_restart.task_info)(task)
        if (info.get('task_id')!=task or not info.get('app_id') or type(info.get('finished_at'))not in(int,float)
                or info['finished_at']<=0 or info.get('status')not in prior._TERMINAL):
            raise RuntimeError('First retry task not terminal')
        tasks[task]=info;edge=owners.get(prior.GRANT_KEY+':restart-after:'+task)
        if edge is None:break
        if (edge.get('function_call_id')!=OLD_CALL or edge.get('config_sha256')!=frozen['config_sha256']
                or edge.get('predecessor_task_id')!=task
                or worker_restart.stable_input_id(edge.get('input_id'))!=worker_restart.stable_input_id(frozen['input_id'])):
            raise RuntimeError('First retry takeover changed')
        task=edge['task_id']
    if len({t['app_id']for t in tasks.values()})!=1:raise RuntimeError('First retry apps differ')
    if {t['app_id']for t in tasks.values()}!={t['app_id']for t in original['tasks'].values()}:
        raise RuntimeError('First retry and original CPU apps differ')
    graph=load_graph()if load_graph else _graph()
    if (len(graph)!=1 or graph[0].get('call_id')!=OLD_CALL or graph[0].get('status')!='FAILURE'
            or graph[0].get('children')!=[] or graph[0].get('task_id')not in ('',task)
            or worker_restart.stable_input_id(graph[0].get('input_id'))!=worker_restart.stable_input_id(frozen['input_id'])):
        raise RuntimeError('First retry failed graph changed')
    evidence=verify_state(load_state()if load_state else local_state(state_root))
    if owners.get(prior.GRANT_KEY+':terminal')is not None:raise RuntimeError('First retry already completed')
    if current_invocation is None:
        absent=target_absent()if target_absent else not contained(state_root,'runs/'+RUN).exists()
        if not absent:raise RuntimeError('Pin successor target already exists')
    return {'status':'VERIFIED_PRE_SPAWN_PIN_FAILURE','old_call':OLD_CALL,'old_grant_sha256':fingerprint(grant),
            'original_proof':original,'state_proof':evidence,'tasks':tasks}


def _graph():
    import modal
    def node(v):return {'call_id':v.function_call_id,'input_id':v.input_id,'task_id':v.task_id,
                         'status':getattr(v.status,'name',str(v.status)),'children':[node(c)for c in v.children]}
    return [node(v)for v in modal.FunctionCall.from_id(OLD_CALL).get_call_graph()]


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None,state_root=Path('/state'),predecessor_inspector=None):
    if invocation is None:raise RuntimeError('Trusted successor identity required')
    inspector=predecessor_inspector or inspect_predecessor;exists=owners.get(GRANT_KEY)is not None
    proof=inspector(config,owners,state_root,current_invocation=invocation if exists else None)
    candidate={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],'owner':OLD_OWNER,
               'predecessor_evidence_sha256':fingerprint(proof),'old_admission_reservation_preserved':proof['state_proof']['admission_reservation'],
               'helper_allowance':config['runtime_profile']['helper_allowance'],'controller_requests':0,'allowance_reset':False}
    grant,restarting=worker_restart.admit(owners,GRANT_KEY,candidate,invocation,config,inspect_task=inspect_task or worker_restart.task_info)
    inspector(config,owners,state_root,current_invocation=invocation if restarting else None)
    return {'key':GRANT_KEY,'value':grant},restarting


def execute_comparison(*args,**kwargs):
    import sys
    return base.execute_comparison(*args,service=sys.modules[__name__],**kwargs)
