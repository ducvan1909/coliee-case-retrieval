"""One fenced successor under the retained original B campaign owner."""
from copy import deepcopy
from pathlib import Path
import shutil

from .delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core
from pipeline_v2.experiments.cm4_modal_runtime import survey_ab
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once

STAGE='survey-b-resume'
VERSION='cm4-survey-b-resume-launch-v1'
FENCE='survey-b-resume-once:'+core.SOURCE_RUN


def launch(manifest_sha,contract):
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':core.TARGET,
        'source_contract':deepcopy(contract),'allow_provider_execution':True,
        'max_new_controller_calls':1096,'allow_materialization':True,'allowance_reset':False}


def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.agent_harness.contracts import encode
    core.validate_contract(config['source_contract'])
    expected=launch(manifest_sha,config['source_contract'])
    if encode(config)!=encode(expected) or run_id!=core.TARGET:
        raise ValueError('Exact survey B successor launch required')
    return config


def tip(contract):
    return contract['source_tip']


def grant_key(contract):
    return 'survey-b-resume:'+core.SOURCE_RUN+':'+tip(contract)['sha256']


def verify_owner(owners,contract):
    if owners.get('global-cpu-owner')!=contract['source_owner']:
        raise RuntimeError('Retained B campaign owner changed')
    grant=contract['source_grant']
    if owners.get(survey_ab.grant_key('B'))!=grant:
        raise RuntimeError('Original B grant changed')


def claim(owners,config,*,invocation=None,inspect_task=None):
    validate_config(config,config['manifest_sha256'],core.TARGET)
    contract=config['source_contract']
    terminal=owners.get('survey-b-resume-terminal:'+core.SOURCE_RUN)
    if invocation is None or terminal is None:verify_owner(owners,contract)
    value={'version':VERSION,'target_run_id':core.TARGET,'manifest_sha256':config['manifest_sha256'],
        'source_contract':deepcopy(contract),'retained_owner':deepcopy(contract['source_owner']),
        'allowance_reset':False,'max_new_controller_calls':1096}
    restarting=False
    if invocation is not None:
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import admit,task_info
        value,restarting=admit(owners,FENCE,value,invocation,config,inspect_task=inspect_task or task_info)
    elif not owners.put(FENCE,value,skip_if_exists=True):
        raise RuntimeError('B successor already fenced; collect existing call, never resend')
    if not owners.put(grant_key(contract),value,skip_if_exists=True)and not(
            invocation is not None and owners.get(grant_key(contract))==value):
        raise RuntimeError('B source-tip grant exists; retain fence for inspection')
    if terminal is None:verify_owner(owners,contract)
    return (value,restarting)if invocation is not None else value


def finish(owners,config,grant,result):
    operational=result.get('operational_state')
    if (result.get('status') not in ('complete','partial') or result.get('error')
            or not isinstance(operational,dict)
            or set(operational)!={'in_flight','active_action','pending_action','unknown_effects'}
            or any(type(operational[k])is not bool for k in ('in_flight','active_action','pending_action'))
            or type(operational['unknown_effects'])is not int
            or operational['unknown_effects']<0
            or any(operational.values())
            or result.get('unknown_cost',{}).get('input_tokens')
            or result.get('unknown_cost',{}).get('output_tokens')):
        return False
    if result.get('survey_b_resume',{}).get('contract')!=config['source_contract']:
        raise RuntimeError('Missing successor result lineage')
    usage=result.get('components',{}).get('controller',{})
    cost=result.get('cost',{})
    if (type(usage.get('requests'))is not int or not 13<=usage['requests']<=1109
            or type(usage.get('actions'))is not int or not 13<=usage['actions']<=1109
            or type(cost.get('input_tokens'))is not int or cost['input_tokens']<79473
            or type(cost.get('output_tokens'))is not int or cost['output_tokens']<2222):
        raise RuntimeError('Missing cumulative successor accounting before release')
    contract=config['source_contract']
    if owners.get(FENCE)!=grant or owners.get(grant_key(contract))!=grant:
        raise RuntimeError('B successor grant changed before release')
    marker={'target_run_id':core.TARGET,'manifest_sha256':config['manifest_sha256'],
        'source_tip':tip(contract),'status':result['status'],'terminal_review':result.get('terminal_review')}
    key='survey-b-resume-terminal:'+core.SOURCE_RUN
    existing=owners.get(key)
    if existing is not None and existing!=marker:raise RuntimeError('B successor terminal marker differs')
    if existing is None:
        verify_owner(owners,contract)
        if not owners.put(key,marker,skip_if_exists=True)and owners.get(key)!=marker:
            raise RuntimeError('B successor terminal marker differs')
    # An exact terminal marker authorizes an idempotent release. Never pop a
    # later campaign's owner when this same input returns after its release.
    if owners.get('global-cpu-owner')==contract['source_owner']:
        owners.pop('global-cpu-owner')
    return True


def restore_source(state_root,destination,contract):
    destination=Path(destination)
    if destination.exists():raise ValueError('Fresh restore directory required')
    origin=contained(state_root,'runs/'+core.SOURCE_RUN)
    cp=DeltaCheckpoints(origin,{'work':destination/'work','m3_runtime':destination/'m3_runtime'},
        lambda:(_ for _ in ()).throw(AssertionError('Source writes forbidden')),
        {'bundle_sha256':core.SOURCE_BUNDLE_SHA,'run_id':core.SOURCE_RUN})
    current=cp.latest()
    if not current or {k:current[k] for k in ('ordinal','sha256')}!=tip(contract):
        raise RuntimeError('Source B tip changed')
    cp.restore()
    after=cp.latest()
    if {k:after[k] for k in ('ordinal','sha256')}!=tip(contract):raise RuntimeError('B moved during restore')
    return destination/'work'


def execute_resume(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    from .restart_service import execute
    return execute('survey-resume',bundle_id,run_id,spec_relative,manifest_path=manifest_path,
        manifest=manifest,owners=owners,commit=commit,scratch_factory=scratch_factory,
        failure_factory=failure_factory,inputs_root=inputs_root,state_root=state_root)
