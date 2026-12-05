"""Fenced continuation of the paid generation412 B checkpoint."""
from copy import deepcopy
from pathlib import Path

from .delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained

STAGE='live-checkpoint'
VERSION='cm4-live-checkpoint-launch-v1'
FENCE='live-checkpoint-once:'+core.SOURCE_RUN


def launch(manifest_sha,contract):
    core.validate_contract(contract)
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':core.TARGET,
        'source_contract':deepcopy(contract),'allow_provider_execution':True,
        'max_new_controller_calls':1014,'allow_materialization':True,'allowance_reset':False}


def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.agent_harness.contracts import encode
    if encode(config)!=encode(launch(manifest_sha,config['source_contract']))or run_id!=core.TARGET:
        raise ValueError('Exact paid checkpoint continuation launch required')
    return config


def tip(contract):return contract['source_tip']


def grant_key(contract):return 'live-checkpoint:'+core.SOURCE_RUN+':'+tip(contract)['sha256']


def verify_owner(owners,contract):
    core.validate_contract(contract)
    for key,value in contract['source_grants'].items():
        if owners.get(key)!=value:raise RuntimeError('Retained source owner/grant changed: '+key)


def claim(owners,config,*,invocation=None,inspect_task=None):
    validate_config(config,config['manifest_sha256'],core.TARGET)
    contract=config['source_contract'];verify_owner(owners,contract)
    value={'version':VERSION,'target_run_id':core.TARGET,'manifest_sha256':config['manifest_sha256'],
        'source_contract':deepcopy(contract),'retained_owner':deepcopy(contract['source_owner']),
        'allowance_reset':False,'max_new_controller_calls':1014}
    restarting=False
    if invocation is not None:
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import admit,task_info
        value,restarting=admit(owners,FENCE,value,invocation,config,inspect_task=inspect_task or task_info)
    elif not owners.put(FENCE,value,skip_if_exists=True):
        raise RuntimeError('Checkpoint successor already fenced; collect existing call')
    if not owners.put(grant_key(contract),value,skip_if_exists=True)and not(
            invocation is not None and owners.get(grant_key(contract))==value):
        raise RuntimeError('Checkpoint source-tip grant exists; retain fence')
    verify_owner(owners,contract)
    return (value,restarting)if invocation is not None else value


def restore_source(state_root,destination,contract):
    core.validate_contract(contract);destination=Path(destination)
    if destination.exists():raise ValueError('Fresh restore directory required')
    cp=DeltaCheckpoints(contained(state_root,'runs/'+core.SOURCE_RUN),
        {'work':destination/'work','m3_runtime':destination/'m3_runtime'},
        lambda:(_ for _ in ()).throw(AssertionError('Source writes forbidden')),
        {'bundle_sha256':core.SOURCE_BUNDLE,'run_id':core.SOURCE_RUN})
    before=cp.latest()
    if not before or{k:before[k]for k in('ordinal','sha256')}!=tip(contract):
        raise RuntimeError('Paid source tip changed')
    cp.restore();(destination/'m3_runtime').mkdir(parents=True,exist_ok=True);after=cp.latest()
    if{k:after[k]for k in('ordinal','sha256')}!=tip(contract):raise RuntimeError('Source moved during restore')
    return destination/'work'


def finish(owners,config,grant,result):
    # Historical unknown cost is retained, so this continuation never releases
    # the original campaign owner. The durable service result prevents reruns.
    if result.get('live_checkpoint',{}).get('contract')!=config['source_contract']:
        raise RuntimeError('Missing paid checkpoint result lineage')
    if owners.get(FENCE)!=grant or owners.get(grant_key(config['source_contract']))!=grant:
        raise RuntimeError('Checkpoint successor grant changed')
    verify_owner(owners,config['source_contract'])
    return False


def execute_resume(bundle_id,run_id,spec_relative,**kwargs):
    from .restart_service import execute
    return execute('live-checkpoint',bundle_id,run_id,spec_relative,**kwargs)
