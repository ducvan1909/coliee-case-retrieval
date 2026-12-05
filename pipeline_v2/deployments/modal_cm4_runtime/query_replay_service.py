"""One new experiment: fixed survey choices, regenerated queries, P10 review."""
from copy import deepcopy
from pathlib import Path
import uuid
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,worker_restart,runtime_profile
from . import catalog_recovery_service as prior

VERSION='cm4-frozen-query-replay-launch-v1'
RUN='cpu-query-replay-053591-20261204-01'
STAGE='query-replay'
FENCE='frozen-query-replay-once:053591:decoder-p10-v1'
GRANT_KEY=FENCE
SOURCE_CONTRACT_SHA='26904fcbaadb610d978bf7d9bb39a8ca113a90f77306d68814d6d8bafe1b9a3d'
PRIOR_MANIFEST='fbb61e1d321a87311abc3c03afe9bc33045587c9e3b6633f855c3a736ec53cd1'
PRIOR_REVIEW_SHA='17a261ff221c8b830ec0b991c6d374b9bb0fab6e386b9ce619e7f46ffdb2bfe3'
HISTORICAL_COST={'input_tokens':2155721,'output_tokens':32913}


def launch(manifest_sha,contract):
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,
        'source_contract':deepcopy(contract),'runtime_profile':runtime_profile.fresh_descriptor(),
        'allow_provider_execution':True,'allow_materialization':True,
        'max_new_controller_calls':1059,'query_generation_calls':21,
        'historical_controller_requests':29,'combined_controller_cap':1109,
        'historical_cost':deepcopy(HISTORICAL_COST),'allowance_reset':False,
        'import_old_retrieval_cache':False,'import_old_review_decisions':False}


def validate_config(config,manifest_sha,run_id):
    contract=config.get('source_contract',{})
    expected=launch(manifest_sha,contract)
    if(fingerprint(contract)!=SOURCE_CONTRACT_SHA or config!=expected
            or fingerprint(config)!=fingerprint(expected)or run_id!=RUN):
        raise ValueError('Exact fixed-survey query replay scope required')
    return config


def inspect_predecessor(config,owners):
    validate_config(config,config['manifest_sha256'],RUN)
    if fingerprint(owners.get(core.OLD_GRANT))!=prior.OLD_GRANT_SHA:
        raise RuntimeError('Original survey grant changed; never reset it')
    marker=owners.get(prior.FENCE+':terminal')
    if(not isinstance(marker,dict)or marker.get('manifest_sha256')!=PRIOR_MANIFEST
            or marker.get('run_id')!=prior.RUN or marker.get('status')!='partial'
            or(marker.get('terminal_review')or{}).get('sha256')!=PRIOR_REVIEW_SHA):
        raise RuntimeError('Exact completed prior recovery terminal proof required')
    return {'source_run_id':core.SOURCE_RUN,'source_contract_sha256':SOURCE_CONTRACT_SHA,
            'prior_terminal':deepcopy(marker),'historical_cost':deepcopy(HISTORICAL_COST)}


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None):
    inspect_predecessor(config,owners)
    existing=owners.get(FENCE)
    if existing is None and owners.get('global-cpu-owner')is not None:
        raise RuntimeError('Another CPU run owns global slot')
    if invocation is None and existing is not None:raise RuntimeError('Replay already admitted; collect saved call')
    owner={'run_id':RUN,'bundle_id':bundle_id,'stage':STAGE,'nonce':uuid.uuid4().hex}
    grant={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],'owner':owner,
        'source_contract_sha256':SOURCE_CONTRACT_SHA,'query_generation_calls':21,
        'review_controller_calls':1059,'historical_controller_requests':29,'combined_controller_cap':1109,
        'helper_allowance':config['runtime_profile']['helper_allowance'],'allowance_reset':False}
    restarting=False
    if invocation is not None:
        grant,restarting=worker_restart.admit(owners,FENCE,grant,invocation,config,
            inspect_task=inspect_task or worker_restart.task_info)
        owner=grant['owner']
    elif not owners.put(FENCE,grant,skip_if_exists=True):raise RuntimeError('Replay admission raced')
    terminal=owners.get('independent-case-terminal:'+RUN)
    if terminal is None and not owners.put('global-cpu-owner',owner,skip_if_exists=True)and not(
            invocation is not None and owners.get('global-cpu-owner')==owner):
        raise RuntimeError('Global owner raced; retain replay grant for inspection')
    return ({'key':FENCE,'value':grant},restarting)if invocation is not None else {'key':FENCE,'value':grant}


def restore_source(state_root,destination,contract):
    # Exact original generation358; the source trial was not resumed or edited.
    return prior.restore_source(state_root,destination,contract)


def finish(owners,config,grant,result):
    from .restart_service import finish_fresh
    return finish_fresh(owners,config,grant,result)


def generation_failure(workdir,exc):
    usage=core.generation_usage(workdir)
    unknown=bool(usage.get('unknown_input_calls')or usage.get('unknown_output_calls')or usage.get('unknown_calls'))
    new={'input_tokens':usage.get('known_input_tokens',0),'output_tokens':usage.get('known_output_tokens',0)}
    return {'status':'unknown'if unknown else 'failure','query_id':'053591.txt','prediction':[],
        'error':{'type':type(exc).__name__,'message':str(exc)},'whole_case_complete':False,'final':None,
        'cost':{'input_tokens':None if unknown else HISTORICAL_COST['input_tokens']+new['input_tokens'],
                'output_tokens':None if unknown else HISTORICAL_COST['output_tokens']+new['output_tokens'],'latency_ms':None},
        'unknown_cost':{'input_tokens':unknown,'output_tokens':unknown,'latency_ms':True},
        'new_known_cost_floor':new,'campaign_known_cost_floor':{k:HISTORICAL_COST[k]+new[k]for k in new},
        'components':{'query_generation':usage},'query_replay':{'generation_complete':False,'historical_cost':HISTORICAL_COST},
        'safe_to_resume':False,'cost_scope':'prior completed trial plus current generation attempts; no review started'}


def execute_replay(bundle_id,run_id,spec_relative,**kwargs):
    from .restart_service import execute
    return execute('query-replay',bundle_id,run_id,spec_relative,**kwargs)
