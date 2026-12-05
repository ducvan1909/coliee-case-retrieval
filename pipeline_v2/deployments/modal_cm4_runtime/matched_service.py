"""One source-frozen matched retrieval diagnostic; no controller generation."""
from copy import deepcopy
from pathlib import Path
import uuid,shutil

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once,extract_bundle
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart

VERSION='cm4-matched-retrieval-launch-v1'
RUN='cpu-matched-053591-20261203-01'
STAGE='retrieval-compare'
SOURCE_RUN='cpu-fresh-053591-20261201-01'
SOURCE_BUNDLE_SHA='48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9'
GRANT_KEY='matched-retrieval:053591:20261203-01'

def launch(manifest_sha):
    from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import descriptor
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,
        'source_run_id':SOURCE_RUN,'source_bundle_sha256':SOURCE_BUNDLE_SHA,
        'runtime_profile':descriptor(),'allow_provider_execution':True,'allow_materialization':True,
        'max_new_controller_calls':0,'matched_retrieval_authorized':True}

def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile
    runtime_profile.validate(config.get('runtime_profile'),runtime_profile.apply({}))
    if config!=launch(manifest_sha) or run_id!=RUN:raise ValueError('Exact matched diagnostic launch required')
    if type(config.get('max_new_controller_calls'))is not int:raise ValueError('Controller allowance must be integer zero')
    for key in ('allow_provider_execution','allow_materialization','matched_retrieval_authorized'):
        if config.get(key)is not True:raise ValueError('Explicit matched diagnostic authorization required')
    return config

def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None):
    validate_config(config,config.get('manifest_sha256'),config.get('target_run_id'))
    if owners.get(GRANT_KEY)is None and owners.get('global-cpu-owner')is not None:
        raise RuntimeError('Global CPU owner active')
    owner={'run_id':RUN,'bundle_id':bundle_id,'stage':STAGE,'nonce':uuid.uuid4().hex}
    grant={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],'owner':owner,
        'source_run_id':SOURCE_RUN,'source_bundle_sha256':SOURCE_BUNDLE_SHA,
        'controller_requests':0,'helper_allowance':deepcopy(config['runtime_profile']['helper_allowance'])}
    restarting=False
    if invocation is not None:
        grant,restarting=worker_restart.admit(owners,GRANT_KEY,grant,invocation,config,
            inspect_task=inspect_task or worker_restart.task_info);owner=grant['owner']
    elif not owners.put(GRANT_KEY,grant,skip_if_exists=True):
        raise RuntimeError('Matched diagnostic already admitted; collect saved call')
    if not owners.put('global-cpu-owner',owner,skip_if_exists=True) and owners.get('global-cpu-owner')!=owner:
        raise RuntimeError('Global CPU owner raced; retain grant for inspection')
    value={'key':GRANT_KEY,'value':grant}
    return (value,restarting)if invocation is not None else value

def execute_comparison(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state'),service=None,backend=None):
    import sys
    service=service or sys.modules[__name__]
    from .delta_checkpoints import DeltaCheckpoints
    from .qdrant_service import sidecar,verify_snapshot_database
    from .app import check_scratch_space
    from pipeline_v2.checkpoint_tracking import Registry,activate
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from pipeline_v2.experiments.cm4_modal_runtime import matched_retrieval
    backend=backend or matched_retrieval
    source_run=getattr(service,'SOURCE_RUN',SOURCE_RUN)
    expected_controller=getattr(service,'CONTROLLER_REQUESTS',0)
    config=service.validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    if bundle_id!=digest(manifest_path)[:24]:raise RuntimeError('Matched bundle differs')
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime.fresh_case import FUNCTION_IDS
    endpoint=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if (modal.Workspace.from_context().hydrate().name!='vanmmm400'
            or endpoint.object_id!=FUNCTION_IDS['cpu']):
        raise RuntimeError('Matched execution account/CPU differs')
    identity=worker_restart.runtime_identity()
    terminal=owners.get(service.GRANT_KEY+':terminal')
    expected_terminal={'manifest_sha256':config['manifest_sha256'],'run_id':run_id,'status':'complete'}
    if terminal is not None and terminal!=expected_terminal:
        raise RuntimeError('Matched terminal marker binding differs')
    if service.STAGE in('retrieval-compare-retry','retrieval-compare-pin-retry'):
        grant,restarting=service.claim(owners,config,bundle_id,invocation=identity,state_root=state_root)
    else:grant,restarting=service.claim(owners,config,bundle_id,invocation=identity)
    target=contained(state_root,'runs/'+run_id)
    if target.exists()and any(target.iterdir())and not restarting:raise RuntimeError('Existing diagnostic state without authenticated restart')
    with scratch_factory(run_id) as directory:
        scratch=Path(directory);check_scratch_space(scratch,manifest)
        root=extract_bundle(resolve_archive(Path(manifest_path).parent,inputs_root),scratch/'root',manifest_path)
        mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
        if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
        mutable.mkdir(parents=True);work=scratch/'work';work.mkdir()
        roots={'work':work,'m3_runtime':mutable}
        cp=DeltaCheckpoints(target,roots,commit,{'bundle_sha256':digest(manifest_path),'run_id':run_id})
        if restarting:
            cp.recover_interrupted_publication(worker_restart.takeover_proof(owners,service.GRANT_KEY,identity,cp.binding));cp.restore()
        registry=Registry(roots)
        def checkpoint(reason):
            with registry.barrier() as changes:return cp.write(reason,changes=changes)
        with failure_factory(work,cp,scratch/'qdrant/server.log'):
            with activate(registry):
                saved=work/'service-result.json'
                if terminal is not None and not saved.exists():
                    raise RuntimeError('Matched terminal marker requires restored saved result; no provider restart')
                if saved.exists():result=read_json(saved)
                else:
                    prior_admission=({'reservation':grant['value']['old_admission_reservation_preserved'],
                        'provider_spawn_proven_not_reached':True,'predecessor_call_id':service.OLD_CALL}
                        if service.STAGE=='retrieval-compare-pin-retry' else None)
                    backend.prepare_from_checkpoint(root,contained(state_root,'runs/'+source_run),work,manifest,
                        source_restore_root=scratch/'source',prior_admission=prior_admission)
                    checkpoint('matched_plan_before_provider')
                    hit=find_verified_snapshot(manifest,inputs_root,state_root,commit=commit)
                    if hit is None:raise RuntimeError('Verified full snapshot missing')
                    with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=manifest['retrieval']['collection']):
                        verify_snapshot_database(manifest)
                        result=backend.run_comparison(root,work,checkpoint,manifest,prior_admission=prior_admission)
                    write_once(saved,result);checkpoint('matched_result_before_owner_release')
        clean=result.get('status')=='complete' and result.get('controller_requests')==expected_controller
        if clean:
            marker={'manifest_sha256':config['manifest_sha256'],'run_id':run_id,'status':'complete'}
            if not owners.put(service.GRANT_KEY+':terminal',marker,skip_if_exists=True)and owners.get(service.GRANT_KEY+':terminal')!=marker:
                raise RuntimeError('Matched terminal marker differs')
            if owners.get('global-cpu-owner')==grant['value']['owner']:owners.pop('global-cpu-owner')
        return {'bundle_id':bundle_id,'run_id':run_id,'stage':service.STAGE,'result':result,
            'owner_retained_for_inspection':not clean,'controller_requests':expected_controller}
