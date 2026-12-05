"""Pure contracts and read-only audits for adoption of the paid gen142 run."""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import json
from pipeline_v2.agent_harness.contracts import fingerprint,encode
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from .bundle import read_json,digest,contained
from . import live_checkpoint as source,worker_restart

VERSION='cm4-paid-run-adoption-v1'
CONTRACT_VERSION='cm4-paid-run-adoption-contract-v1'
RUN=source.TARGET
EXECUTION_MANIFEST='6920525583f690949cdc44a9fe045517d99e10922f1359d14e00cbc8e402460c'
EXECUTION_CONFIG='9c72186687209ae0b0fba7d7594887d75c9d3a877965dcdb0c713d1df2c1c015'
EXECUTION_CALL='fc-01M8TXPTT6X3YX76TCZ5HWPTCS'
SNAPSHOT_SHA='a7d5f27c84e67639fa19019dfb2c782d463f2452e729bd9b32f9432ad962218c'
TIP={'ordinal':142,'sha256':'0bc54049e7c0693324eb59f31f51d9414dfb92c508cf1bc7945f04f6e3b48743'}
PAID_RAW_CANONICAL='94c205cad6cf53cf1cf44c20498e086810ecf0eafab7d9eeb05baeb26ca24d4c'
REPAIR_CALL='fc-01M8VAB07MB4KFARJGK784WS35'
REPAIR_TASK='ta-01M8VAB1758Z8YT1K5T9KF0JKR'
REPAIR_ERROR={'type':'AttributeError','message':"Attempting to get object_id of unhydrated FunctionCall.from_id('fc-01M8TYQVXFN6WXT4GFC0TSMAD4')"}


def require(value,message):
    if not value:raise RuntimeError('Paid adoption: '+message)


def raw_file_sha(raw):
    """Hash the exact captured Windows export encoding, on every platform.

    The immutable direct-provider export uses write_once text output with CRLF.
    This is an explicit evidence encoding, not the host's default newline rule.
    """
    text=json.dumps(raw,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n'
    return sha256(text.replace('\n','\r\n').encode('utf-8')).hexdigest()


def validate_paid_raw(raw,paid):
    require(fingerprint(raw)==PAID_RAW_CANONICAL and raw_file_sha(raw)==paid['raw_sha256'],
        'paid same-call result differs before adoption')


def build_contract(snapshot,execution_launch):
    value={'version':CONTRACT_VERSION,'snapshot':deepcopy(snapshot),
        'snapshot_sha256':fingerprint(snapshot),'execution_launch':deepcopy(execution_launch),
        'execution_launch_sha256':fingerprint(execution_launch)}
    validate_contract(value)
    return value


def validate_contract(contract):
    from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as retry
    require(isinstance(contract,dict)and set(contract)=={'version','snapshot','snapshot_sha256',
        'execution_launch','execution_launch_sha256'}and contract['version']==CONTRACT_VERSION,'closed contract')
    snapshot=contract['snapshot'];launch=contract['execution_launch']
    require(fingerprint(snapshot)==contract['snapshot_sha256']==SNAPSHOT_SHA,'exact verified gen142 proof')
    require(fingerprint(launch)==contract['execution_launch_sha256'],'execution config logical hash')
    retry.validate_config(launch,EXECUTION_MANIFEST,RUN)
    require(snapshot['execution_manifest_sha256']==EXECUTION_MANIFEST
        and snapshot['execution_config_file_sha256']==EXECUTION_CONFIG
        and snapshot['source_tip']==TIP and snapshot['run_id']==RUN
        and snapshot['source_usage']['requests']==141 and snapshot['source_usage']['actions']==139,
        'paid source identity and cumulative counters')
    require(snapshot['paid_request']['returned_sha256']is None,'original pending result must remain absent')
    require(snapshot['workspace']=='vanmmm400'and snapshot['environment']=='main'
        and snapshot['function_id']==source.fresh_case.FUNCTION_IDS['cpu'],'execution target')
    return contract


def validate_repair(repair,contract):
    require(isinstance(repair,dict)and set(repair)=={'predecessor_call_id','source_tip',
        'predecessor_grant','task_id','error'},'closed lazy-call repair')
    tip=repair['source_tip'];grant=repair['predecessor_grant']
    require(repair['predecessor_call_id']==REPAIR_CALL and repair['task_id']==REPAIR_TASK
        and repair['error']==REPAIR_ERROR,'exact failed lazy-call predecessor')
    require(isinstance(tip,dict)and set(tip)=={'ordinal','sha256'}and type(tip['ordinal'])is int
        and tip['ordinal']==145 and isinstance(tip['sha256'],str)and len(tip['sha256'])==64
        and all(c in'0123456789abcdef'for c in tip['sha256']),'repair source tip')
    require(isinstance(grant,dict)and grant.get('version')==VERSION and grant.get('run_id')==RUN
        and isinstance(grant.get('control_manifest_sha256'),str)
        and grant['control_manifest_sha256'].startswith('696b5e6b7328ac4480567c2d')
        and len(grant['control_manifest_sha256'])==64
        and grant.get('execution_manifest_sha256')==EXECUTION_MANIFEST
        and grant.get('adoption_contract_sha256')==fingerprint(contract)
        and grant.get('allowance_reset')is False and grant.get('remaining_new_controller_requests')==968,
        'repair predecessor grant')
    old=launch(grant['control_manifest_sha256'],contract)
    restart=grant.get('worker_restart',{})
    worker_restart.validate_identity({'input_id':restart.get('input_id'),
        'function_call_id':restart.get('function_call_id'),'task_id':restart.get('initial_task_id')})
    require(restart.get('version')==worker_restart.VERSION
        and restart.get('function_call_id')==REPAIR_CALL and restart.get('initial_task_id')==REPAIR_TASK
        and restart.get('config_sha256')==fingerprint(old),'repair predecessor invocation binding')
    return repair


def launch(control_manifest_sha,contract,*,repair=None):
    validate_contract(contract)
    require(isinstance(control_manifest_sha,str)and len(control_manifest_sha)==64
        and all(c in'0123456789abcdef'for c in control_manifest_sha),'control manifest hash')
    value={'version':VERSION,'manifest_sha256':control_manifest_sha,'target_run_id':RUN,
        'adoption_contract':deepcopy(contract),'allow_provider_execution':True,'allow_materialization':True,
        'allowance_reset':False,'max_new_controller_calls':968,'execution_scope_controller_calls':1014}
    if repair is not None:value['repair']=deepcopy(validate_repair(repair,contract))
    return value


def validate_config(config,manifest_sha,run_id):
    require(isinstance(config,dict)and encode(config)==encode(launch(manifest_sha,config['adoption_contract'],
        repair=config.get('repair')))
        and run_id==RUN,'exact finite adoption config')
    return config


def lineage(config):
    contract=config['adoption_contract'];snapshot=contract['snapshot']
    return {'version':VERSION,'contract_sha256':fingerprint(contract),
        'execution_manifest_sha256':EXECUTION_MANIFEST,'execution_call_id':EXECUTION_CALL,
        'original_paid_tip':deepcopy(TIP),'paid_request':deepcopy(snapshot['paid_request']),
        'snapshot_sha256':contract['snapshot_sha256'],'allowance_reset':False}


def audit_restored(work,m3,contract,*,initial):
    """Inspect exact old artifacts; never relocate or rewrite an old spec."""
    validate_contract(contract);snapshot=contract['snapshot'];work=Path(work)
    if initial:
        require(source.inventory(work)==snapshot['source_files'],'paid work inventory changed')
        require(source.inventory(m3)==snapshot['source_m3_files'],'paid m3 inventory changed')
    else:
        # New append-only progress is allowed, but original identity/config,
        # witness spec, readiness and invocation baseline remain byte-exact.
        for name in ('cloud-spec.json','live-checkpoint-ready.json','worker-invocation-baseline.json'):
            require(digest(work/name)==snapshot['source_files'][name]['sha256'],'frozen execution file changed: '+name)
    spec=read_json(work/'cloud-spec.json');part=spec['live_checkpoint'];paths=snapshot['saved_paths']
    paid=snapshot['paid_request'];folder=contained(work/'effects',paid['effect'])
    if (folder/'raw.json').exists():
        validate_paid_raw(read_json(folder/'raw.json'),paid)
        if (folder/'returned.json').exists():
            require(read_json(folder/'returned.json')['raw_sha256']==digest(folder/'raw.json'),
                'recovered paid return seal differs')
    require(all(spec[k]==paths[k]for k in('data_root','workdir','job_dir'))
        and all(part[k]==paths[k]for k in('source_work','source_m3','source_manifest_path')),
        'old execution paths changed')
    require(spec['manifest_sha256']==EXECUTION_MANIFEST and spec['live_checkpoint']['contract']==
        contract['execution_launch']['source_contract'],'old execution source/profile changed')
    state=RunState(Ledger(work/'native/session').read())
    if initial:
        require(state.usage()==snapshot['source_usage'],'source controller usage changed')
        paid=snapshot['paid_request'];admission=state.in_flight
        require(admission and admission['request_id']==paid['request_id']
            and fingerprint(admission)==paid['admission_sha256'],'paid admission changed')
        folder=contained(work/'effects',paid['effect'])
        require(not(folder/'raw.json').exists()and not(folder/'returned.json').exists(),
            'original source pending receipt changed')
        attempt=read_json(folder/'attempt.json');submission=read_json(folder/'submission.json')
        require(attempt['payload_sha256']==paid['payload_sha256']and submission['call_id']==paid['call_id'],
            'persisted paid same-call identity changed')
        usage=source.SourceAuditRPCJournal(work/'helper-rpc',
            part['contract']['source_helper_limits']).usage()
        require(usage==snapshot['source_helper_usage'],'paid helper accounting changed')
    baseline=worker_restart.load_baseline(work,spec)
    require(baseline['controller_baseline']['requests']==95,'original invocation baseline reset')
    return spec
