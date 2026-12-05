"""Exact gen88 continuation after attested pre-provider checkpoint failure.

No model result is invented. The original unknown receipt and its conservative
debit remain in the child ledger beside a separately validated abort event.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil

from pipeline_v2.agent_harness.contracts import encode,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from .bundle import contained,digest,read_json,write_once

VERSION='cm4-pre-effect-continuation-v1'
CONTRACT_VERSION='cm4-pre-effect-source-v1'
GEN='44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444'
BUNDLE='f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a'
DB='3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676'
REQUEST='31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5'
RUN='cpu-account-vanmmm400-20261130-01'
CPU_CALL='fc-01M8NKD0RB3AFSB1VXYZ7C71G6'
ATTESTATION='1c97f02d754ce69560850c28e8d51560a47f2aa9b5a3e836734a776bbb31f6a0'
EFFECT='work/effects/000028-5ab037b4ec22e30e/'
HISTORY_SHA={84:'19928567276724a1cf10fabb17eebe8daaaad1f09033a786735a0c6235561b82',
    85:'4482b2990437be41ec9b0d0b26d5560cb449dedc5f8241bc8ce70ee9ed998746',
    86:'bf846c37d34f58657e5ef575b81460c546c7ec4a6191a444eeb8b9d605d51989',
    87:'c919fb1bbdb0c4f51edc9e2e2a540e4115030d403c276a97efd11516986482e6',88:GEN}


def require(condition,message):
    if not condition:raise ValueError('Pre-effect proof failed: '+message)


def event_hash(events):
    h=sha256(b'[')
    for index,event in enumerate(events):
        if index:h.update(b',')
        h.update(encode(event))
    h.update(b']');return h.hexdigest()


def validate_attestation(evidence,source_manifest):
    evidence=Path(evidence);probe=evidence/'probe';result=read_json(probe/'result.json')
    require(digest(probe/'result.json')==ATTESTATION,'exact sdk3 result')
    require(result['status']=='ATTESTED_OLD_DEPLOYMENT_MOUNTED_SOURCE_ONLY_NOT_RECONCILED'
        and result['expected_manifest_sha256']==BUNDLE and result['function_id']=='fu-jFvyrwfnzo3v2gMypEmJzj', 'attested deployment')
    receipt=read_json(probe/'hash-exec-receipt.json');record=read_json(probe/'mounted-source-hashes.json')
    require(digest(probe/'hash-exec-receipt.json')==result['hash_exec_receipt_sha256']
        and digest(probe/'mounted-source-hashes.json')==result['source_hash_record_sha256'],'attested receipts')
    require(receipt['exit_code']==0 and receipt['phase']=='captured'and receipt['error_type']is None
        and receipt['stream_complete']=={'stdout':True,'stderr':True}and not receipt['stream_errors'],'complete successful exec')
    for name in ('stdout','stderr'):
        p=probe/receipt['streams'][name]['path'];info=receipt['streams'][name]
        require(p.name=='hash-exec.'+name+'.bin'and digest(p)==info['sha256']and p.stat().st_size==info['bytes'],'stream bytes')
    require((probe/'hash-exec.stderr.bin').stat().st_size==0,'expected empty stderr')
    text=(probe/'hash-exec.stdout.bin').read_text(encoding='utf-8')
    marker='CM4_SOURCE_ATTESTATION_JSON='
    lines=[line[len(marker):]for line in text.splitlines()if line.startswith(marker)]
    require(len(lines)==1 and json.loads(lines[0])==record,'exact stdout marker')
    code={r['path']:r['sha256']for r in record['files']}
    require(len(record['files'])==len(code)==197 and code==source_manifest['code']and record['root']=='/opt/cm4','all old mounted code')
    before=read_json(probe/'metadata-before.json');after=read_json(probe/'metadata-after.json');cleanup=read_json(probe/'cleanup.json')
    require(before['history']==after['history']==result['deployment_history']
        and before['history'][0]=={'version':'v2','time_deployed':'2026-11-30T06:45:29+00:00'},'unchanged old deployment history')
    require(before['function_id']==after['function_id']==result['function_id']and before['app_id']==after['app_id']==result['app_id'],'same endpoint')
    require(cleanup['autoscaler_min_zero_restored']and cleanup['cpu_container_quiescence_confirmed']and cleanup['cleanup_error_type']is None,'clean source probe')
    require(result['function_inputs_submitted']==result['model_calls_submitted']==0 and result['owner_grant_volume_writes']==0,'zero provider inputs')
    return {p.relative_to(evidence).as_posix():digest(p)for p in sorted(probe.iterdir())if p.is_file()}


def inspect_source(root,envelope,evidence):
    root,envelope,evidence=map(Path,(root,envelope,evidence));work=envelope/'restored/work'
    require(digest(envelope/'generation.json')==(envelope/'generation.sha256').read_text().strip()==GEN,'generation seal')
    meta=read_json(envelope/'generation.json')
    require(meta['ordinal']==88 and meta['binding']=={'run_id':RUN,'bundle_sha256':BUNDLE}
        and len(meta['files'])==5140 and sum(x['bytes']for x in meta['files'].values())==1149283953,'source inventory')
    source_manifest=read_json(evidence/'source-manifest.json')
    require(digest(evidence/'source-manifest.json')==BUNDLE,'old manifest')
    attested=validate_attestation(evidence,source_manifest)
    history=[]
    for ordinal,reason in [(84,'provider_attempt:controller'),(85,'provider_submitted'),(86,'provider_returned'),
            (87,'native_terminal_state'),(88,'native_finished')]:
        p=evidence/'recent-generations'/f'{ordinal:020d}.json';raw=p.read_bytes();value=json.loads(raw)
        require(sha256(raw).hexdigest()==p.with_suffix('.sha256').read_text().strip()==HISTORY_SHA[ordinal],'history exact pin/seal')
        require(value['ordinal']==ordinal and value['reason']==reason and value['binding']==meta['binding'],'contiguous checkpoint reasons')
        if ordinal==88:require(raw==(envelope/'generation.json').read_bytes(),'same latest generation')
        history.append({'ordinal':ordinal,'reason':reason,'sha256':sha256(raw).hexdigest()})
    require(sorted(n for n in meta['files']if n.startswith(EFFECT))==[EFFECT+'attempt.json'],'no provider submission/return')
    db=work/'native/session/events.sqlite3';require(digest(db)==DB,'exact source DB')
    events=Ledger(db.parent).read();state=RunState(events)
    require(len(events)==1696 and events[-1]['kind']=='run_stopped'and state.final['stop_detail']=='transport_unknown','source terminal')
    require(not state.in_flight and not state.active_action and not state.pending_action,'clean action boundary')
    admission=state.requests[REQUEST];receipt=state.receipts[REQUEST]
    require(admission['seq']==1694 and receipt['seq']==1695 and receipt['status']=='unknown'and not receipt['received_response']
        and receipt['action']is None and receipt['transport_metadata']['call_id']is None,'original unreceived unknown')
    require(not any(e['kind']=='action_started'and e['request_id']==REQUEST for e in events),'no action for aborted request')
    def verified(name):
        p=contained(envelope/'restored',name);info=meta['files'][name]
        require(p.stat().st_size==info['bytes']and digest(p)==info['sha256'],'source control artifact: '+name)
        return read_json(p)
    effect=verified(EFFECT+'attempt.json');manifest=verified('work/native/session/'+admission['cm_manifest_path'])
    require(fingerprint(effect['payload'])==effect['payload_sha256']and fingerprint(manifest)==admission['cm_manifest_sha256'],'attempt/manifest fingerprints')
    spec=verified('work/cloud-spec.json')
    require(spec['manifest_sha256']==BUNDLE and spec['code']==source_manifest['code'],'source spec code')
    args=effect['payload']['args'];packet=admission['cm_prompt_spec']
    require(sha256(args[0].encode()).hexdigest()==packet['rendered_prompt_sha256']
        and args[1]==manifest['schema']and args[2]==packet['output_token_cap']==1024
        and packet['input_tokens']==admission['admitted_input_tokens']==2325,'aborted exact payload')
    require(manifest['cm_prompt_spec']==packet and manifest['payload_sha256']==sha256(admission['payload'].encode()).hexdigest(),'frozen admission')
    usage=state.usage();require((usage['requests'],usage['actions'],usage['unknown_receipts'])==(426,420,1),'source usage')
    require((usage['charged_input_tokens'],usage['charged_output_tokens'])==(1919825,45411),'conservative source charge')
    # All paid helper bytes match the already imported gen300 inventory.
    old=read_json(work/'account-source/generation.json')
    helper_names=[n for n in meta['files']if n.startswith(('work/helper-rpc/','work/waves/','work/helper-allowance.json'))]
    require(set(helper_names)=={n for n in old['files']if n.startswith(('work/helper-rpc/','work/waves/','work/helper-allowance.json'))}
        and all(meta['files'][n]==old['files'][n]for n in helper_names),'unchanged paid helper inventory')
    for name in helper_names:
        p=contained(envelope/'restored',name);require(digest(p)==meta['files'][name]['sha256'],'helper bytes')
    proof={'version':CONTRACT_VERSION,'source_checkpoint_sha256':GEN,'source_bundle_sha256':BUNDLE,
        'source_db_sha256':DB,'source_event_count':1696,'source_prefix_sha256':event_hash(events),
        'request_id':REQUEST,'source_admission_sha256':fingerprint(admission),'original_receipt_seq':1695,'terminal_seq':1696,
        'admitted_input_tokens':2325,'output_token_cap':1024,'attestation_proof_sha256':ATTESTATION,
        'attestation_files':attested,'history':history,
        'inference':'old attested code requires published provider_attempt generation before successful ACK before original.spawn; none exists between sealed86 and terminal87',
        'underlying_checkpoint_exception':'not retained; not asserted',
        'provider_success_invented':False,'reported_usage_invented':False,'conservative_charge_preserved':True}
    return {'proof':proof,'controller_baseline':usage,'controller_budget':spec['controller_budget'],
        'execution_target':spec['execution_target'],'campaign':spec['campaign'],'source_spec':spec}


def source_contract(root,envelope,evidence):
    value=inspect_source(root,envelope,evidence)
    return {'version':CONTRACT_VERSION,'source_checkpoint_sha256':GEN,'source_manifest_sha256':BUNDLE,
        'source_db_sha256':DB,'source_run_id':RUN,'source_cpu_call_id':CPU_CALL,'source_generation':88,
        'source_event_count':1696,'request_id':REQUEST,'attestation_proof_sha256':ATTESTATION,
        'evidence_proof_sha256':fingerprint(value['proof'])}


def verified_source(root,envelope,evidence,contract):
    value=inspect_source(root,envelope,evidence)
    require(contract==source_contract_from(value),'source contract')
    return value


def source_contract_from(value):
    return {'version':CONTRACT_VERSION,'source_checkpoint_sha256':GEN,'source_manifest_sha256':BUNDLE,
        'source_db_sha256':DB,'source_run_id':RUN,'source_cpu_call_id':CPU_CALL,'source_generation':88,
        'source_event_count':1696,'request_id':REQUEST,'attestation_proof_sha256':ATTESTATION,
        'evidence_proof_sha256':fingerprint(value['proof'])}


def abort_fields(value):
    proof=value['proof'];version='cm4-pre-provider-abort-v1';proof_sha=fingerprint(proof)
    fields={k:proof[k]for k in ('source_checkpoint_sha256','source_bundle_sha256','source_db_sha256','source_event_count',
        'source_admission_sha256','original_receipt_seq','terminal_seq','admitted_input_tokens','output_token_cap','attestation_proof_sha256')}
    fields.update(version=version,evidence_proof_sha256=proof_sha,
        abort_id=fingerprint([version,GEN,REQUEST,ATTESTATION,proof_sha]))
    return {'request_id':REQUEST,'abort':fields}


def continued_spec(root,manifest_path,workdir,envelope,evidence,contract,*,authorized=False):
    from .continuation import describe
    root,workdir,envelope,evidence=map(lambda p:Path(p).resolve(),(root,workdir,envelope,evidence))
    manifest=read_json(manifest_path);value=verified_source(root,envelope,evidence,contract)
    spec=deepcopy(value['source_spec'])
    for key in ('recovery','migration','account_migration'):spec.pop(key,None)
    campaign=deepcopy(spec['campaign']);campaign['known_input_tokens']=2840156;campaign['known_output_tokens']=58592
    campaign['charged_controller_slots']+=28
    campaign['remaining_child_allowance']={'controller':903,'embedding':7,'reranker':8}
    spec.update(version=VERSION,data_root=str(root),workdir=str(workdir),job_dir=str(workdir/'native'),
        checkpoint_format='delta-v1',
        manifest_sha256=digest(manifest_path),code=manifest['code'],campaign=campaign,
        pre_effect={'contract':deepcopy(contract),'source_envelope':str(envelope),'evidence':str(evidence)},
        allow_provider_execution=bool(authorized),continuation=describe(root,manifest))
    return spec


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    require(type(spec.get('allow_provider_execution'))is bool and (not allow_execution or spec['allow_provider_execution']),'execution authorization')
    p=spec['pre_effect']
    # Generate the same immutable spec without requiring a synthetic file path.
    from .continuation import describe
    value=verified_source(root,p['source_envelope'],p['evidence'],p['contract']);expected=deepcopy(value['source_spec'])
    for key in ('recovery','migration','account_migration'):expected.pop(key,None)
    campaign=deepcopy(expected['campaign']);campaign.update(known_input_tokens=2840156,known_output_tokens=58592,
        charged_controller_slots=campaign['charged_controller_slots']+28,
        remaining_child_allowance={'controller':903,'embedding':7,'reranker':8})
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        checkpoint_format='delta-v1',
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=spec['manifest_sha256'],code=manifest['code'],campaign=campaign,
        pre_effect=deepcopy(p),allow_provider_execution=spec['allow_provider_execution'],continuation=describe(root,manifest))
    require(spec==expected,'no changed model/config/caps/behavior')
    for name,h in manifest['code'].items():require(digest(contained(root,name))==h,'current code pin: '+name)
    return spec


def seed_engine(engine,root,manifest,contract,envelope,evidence):
    value=verified_source(root,envelope,evidence,contract);source_work=Path(envelope)/'restored/work'
    events=Ledger(source_work/'native/session').read();ledger=engine.harness.ledger;rows=ledger.read()
    require(len(rows)==1 and rows[0]['kind']=='run_created'and rows[0]['initial_result']==events[0]['initial_result']
        and rows[0]['full_query']==events[0]['full_query'],'fresh matching child')
    inventory=read_json(Path(envelope)/'generation.json')['files']
    for path in (source_work/'native/session/manifests').rglob('*'):
        if not path.is_file():continue
        name='work/native/session/manifests/'+path.relative_to(source_work/'native/session/manifests').as_posix()
        require(name in inventory and not path.is_symlink()and digest(path)==inventory[name]['sha256']
            and path.stat().st_size==inventory[name]['bytes'],'every imported frozen manifest')
        target=contained(ledger.path/'manifests',path.relative_to(source_work/'native/session/manifests').as_posix())
        target.parent.mkdir(parents=True,exist_ok=True)
        with path.open('rb')as src,target.open('xb')as dst:shutil.copyfileobj(src,dst)
        from pipeline_v2.checkpoint_tracking import file_written
        file_written(target)
        require(digest(target)==inventory[name]['sha256'],'copied frozen manifest')
    with ledger.writer()as db:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',[(e['seq'],encode({k:v for k,v in e.items()if k!='seq'}))for e in events[1:]])
        rows=ledger.read(db);require(rows[1:]==events[1:],'exact imported source prefix')
        fields=abort_fields(value);check=RunState(rows)
        check.apply({'kind':'request_aborted_before_provider','seq':1697,**fields})
        Ledger.append(db,'request_aborted_before_provider',**fields)
    engine._runtime.invalidate();state=engine.state()
    require(not state.final and not state.pending_action and not state.in_flight and not state.active_action,'no invented pending action')
    for key in ('requests','actions','reported_input_tokens','reported_output_tokens','charged_input_tokens','charged_output_tokens'):
        require(state.usage()[key]==value['controller_baseline'][key],'unchanged charge: '+key)
    return {'status':'SEEDED_ATTESTED_PRE_PROVIDER_ABORT','imported_event_count':1696,'abort_event_seq':1697,
        'abort_id':fields['abort']['abort_id'],'provider_calls':0,'controller_baseline':state.usage(),
        'old_unknown_receipt_preserved':True,'fake_model_response':False}


def install_prepare_authorization(engine):
    """Authorize a new normal request only after the validated abort event."""
    previous=getattr(engine,'_continuation_authorization',None)
    def allowed(state):
        last=state.last_receipt or {}
        return (last.get('request_id')in state.verified_pre_provider_aborts
            and last.get('status')=='unknown'and not state.in_flight and not state.active_action and not state.pending_action)
    engine._continuation_authorization=allowed
    def close():engine._continuation_authorization=previous
    return close
