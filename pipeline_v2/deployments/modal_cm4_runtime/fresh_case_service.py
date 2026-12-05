"""One independent fresh-case run, existing full corpus/snapshot, delta checkpoints."""
from pathlib import Path
import shutil
import uuid

from .delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case as fresh
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once

VERSION='cm4-fresh-case-launch-v6'
RUN='cpu-fresh-053591-oneway-decoder-20261204-01'
STAGE='fresh-case'
GRANT_KEY='independent-experiment:'+fresh.EXPERIMENT+':'+fresh.QUERY+':'+fresh.QUERY_SHA


def launch(manifest_sha):
    from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import fresh_descriptor
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,
        'query_contract':fresh.contract(),'runtime_profile':fresh_descriptor(),
        'allow_provider_execution':True,'max_new_controller_calls':1109,'allow_materialization':True,
        'independent_case_authorized':True,'import_historical_work':False}


def validate_config(config,manifest_sha,run_id):
    if 'survey_ab' in config:
        raise ValueError('Survey A/B launch configurations are retired')
    from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import fresh_descriptor
    from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile
    runtime_profile.validate_fresh(config.get('runtime_profile'),runtime_profile.apply_fresh({}))
    expected={'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,'query_contract':fresh.contract(),
        'runtime_profile':fresh_descriptor(),'allow_provider_execution':True,'max_new_controller_calls':1109,'allow_materialization':True,
        'independent_case_authorized':True,'import_historical_work':False}
    if config!=expected or run_id!=RUN:raise ValueError('Exact fresh case launch scope required')
    for key in ('allow_provider_execution','allow_materialization','independent_case_authorized','import_historical_work'):
        if type(config[key])is not bool:raise ValueError('Fresh launch booleans required')
    if type(config['max_new_controller_calls'])is not int:raise ValueError('Finite integer controller scope required')
    return config


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None):
    validate_config(config,config.get('manifest_sha256'),config.get('target_run_id'))
    if invocation is None and owners.get('global-cpu-owner')is not None:raise RuntimeError('Another CPU run owns global slot')
    if invocation is not None and owners.get(GRANT_KEY)is None and owners.get('global-cpu-owner')is not None:
        raise RuntimeError('Another CPU run owns global slot')
    owner={'run_id':RUN,'bundle_id':bundle_id,'stage':STAGE,'nonce':uuid.uuid4().hex}
    grant={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],
        'query_contract':fresh.contract(),'independent_case':True,'imported_events':0,'owner':owner,
        'controller_requests':1109,'embedding_requests':46,'reranker_requests':24,
        'runtime_profile':config['runtime_profile'],
        'helper_allowance':config['runtime_profile']['helper_allowance']}
    restarting=False
    if invocation is not None:
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import admit,task_info
        grant,restarting=admit(owners,GRANT_KEY,grant,invocation,config,inspect_task=inspect_task or task_info)
        owner=grant['owner']
    elif not owners.put(GRANT_KEY,grant,skip_if_exists=True):raise RuntimeError('This case already admitted; inspect, do not resend')
    terminal=owners.get('independent-case-terminal:'+config['target_run_id'])
    if terminal is None and not owners.put('global-cpu-owner',owner,skip_if_exists=True)and not(
            invocation is not None and owners.get('global-cpu-owner')==owner):
        raise RuntimeError('Global CPU owner raced; retain case grant for inspection')
    value={'key':GRANT_KEY,'value':grant}
    return (value,restarting)if invocation is not None else value


def execute_fresh_case(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    from .restart_service import execute
    return execute('fresh',bundle_id,run_id,spec_relative,manifest_path=manifest_path,
        manifest=manifest,owners=owners,commit=commit,scratch_factory=scratch_factory,
        failure_factory=failure_factory,inputs_root=inputs_root,state_root=state_root)
