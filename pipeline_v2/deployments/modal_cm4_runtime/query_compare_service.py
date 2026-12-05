"""Explicit finite four-arm experiment; old owner/grants remain untouched."""
from copy import deepcopy
from . import matched_service
from pipeline_v2.experiments.cm4_modal_runtime import query_attribution_compare as backend

VERSION='cm4-attribution-query-supplement-launch-v2'
RUN='cpu-variants-053591-query-token448-20261204-01'
STAGE='attribution-query-supplement'
SOURCE_RUN=backend.SOURCE_RUN
GRANT_KEY='experiment:attribution-query-supplement-token448:053591:20261204-01'
CONTROLLER_REQUESTS=4


def launch(manifest_sha):
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,
            'source_run_id':SOURCE_RUN,'source_bundle_sha256':backend.SOURCE_BUNDLE,
            'source_review_sha256':backend.SOURCE_REVIEW_SHA,'allow_provider_execution':True,
            'allow_materialization':True,'max_new_controller_calls':4,'matched_retrieval_authorized':True,
            'runtime_profile':{'version':backend.VERSION,'helper_allowance':deepcopy(backend.LIMITS),
                               'generation_allowance':deepcopy(backend.GENERATION)},
            'manual_attribution_fixtures':True,'import_to_production':False,
            'evaluation_design':'supplemented_variants_not_controlled'}


def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.agent_harness.contracts import fingerprint
    expected=launch(manifest_sha)
    if(config!=expected or fingerprint(config)!=fingerprint(expected)or run_id!=RUN):
        raise ValueError('Exact four-arm query experiment required')
    return config


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None):
    from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
    import uuid
    validate_config(config,config.get('manifest_sha256'),config.get('target_run_id'))
    if owners.get(GRANT_KEY)is None and owners.get('global-cpu-owner')is not None:
        raise RuntimeError('Global CPU owner active; do not clear it')
    owner={'run_id':RUN,'bundle_id':bundle_id,'stage':STAGE,'nonce':uuid.uuid4().hex}
    grant={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],'owner':owner,
           'source_run_id':SOURCE_RUN,'source_bundle_sha256':backend.SOURCE_BUNDLE,
           'controller_requests':4,'helper_allowance':deepcopy(backend.LIMITS),
           'generation_allowance':deepcopy(backend.GENERATION)}
    restarting=False
    if invocation is not None:
        grant,restarting=worker_restart.admit(owners,GRANT_KEY,grant,invocation,config,
            inspect_task=inspect_task or worker_restart.task_info);owner=grant['owner']
    elif not owners.put(GRANT_KEY,grant,skip_if_exists=True):raise RuntimeError('Experiment already admitted; collect saved call')
    if not owners.put('global-cpu-owner',owner,skip_if_exists=True)and owners.get('global-cpu-owner')!=owner:
        raise RuntimeError('Global CPU owner raced; retain grant')
    value={'key':GRANT_KEY,'value':grant}
    return (value,restarting)if invocation is not None else value


def execute_comparison(bundle_id,run_id,spec_relative,**kwargs):
    import sys
    return matched_service.execute_comparison(bundle_id,run_id,spec_relative,
        service=sys.modules[__name__],backend=backend,**kwargs)
