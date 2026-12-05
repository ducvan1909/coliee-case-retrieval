"""One guarded gen272 successor; retain historical grants and conservative costs."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
import uuid

from .checkpoints import Checkpoints,safe_relative
from .delta_checkpoints import DeltaCheckpoints
from . import gen272_rehearsal_service as source
from pipeline_v2.experiments.cm4_modal_runtime import clean_boundary as clean
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once

VERSION='cm4-clean-boundary-launch-v1'
TARGET='cpu-delta-gen272-20261130-01'
STAGE='continue-clean-boundary'
GRANT_KEY='native-clean-boundary:'+source.GEN


def validate_config(config,manifest_hash,run_id):
    keys={'version','manifest_sha256','target_run_id','source_contract','evidence_relative',
        'allow_provider_execution','max_new_controller_calls','allow_materialization','fresh_case_restart_authorized'}
    if (set(config)!=keys or config['version']!=VERSION or config['manifest_sha256']!=manifest_hash
            or run_id!=TARGET or config['target_run_id']!=TARGET or config['allow_provider_execution']is not True
            or type(config['max_new_controller_calls'])is not int or config['max_new_controller_calls']!=814
            or config['allow_materialization']is not True or config['fresh_case_restart_authorized']is not False):
        raise ValueError('Exact clean-boundary launch scope required')
    safe_relative(config['evidence_relative']);part=config['source_contract']
    if (part.get('version')!=clean.CONTRACT_VERSION or part.get('source_checkpoint_sha256')!=source.GEN
            or part.get('source_manifest_sha256')!=source.BUNDLE or part.get('source_db_sha256')!=source.DB
            or part.get('source_run_id')!=source.SOURCE_RUN or part.get('source_cpu_call_id')!=source.SOURCE_CALL
            or part.get('source_generation')!=272 or part.get('source_event_count')!=2053
            or part.get('gate_result_sha256')!=clean.GATE_RESULT):
        raise ValueError('Exact gen272 source contract required')
    source.validate_old_owner(part['source_old_owner'])
    return config


def verify_owners(owners,contract):
    old=contract['source_old_owner']
    if owners.get('global-cpu-owner')!=old:raise RuntimeError('Cancelled source global owner changed')
    for grant in contract['source_grants']:
        if owners.get(grant['key'])!=grant['value']:raise RuntimeError('Historical source grant changed')
    gate=owners.get(source.GATE_KEY)
    if (not isinstance(gate,dict) or gate.get('run_id')!=source.RUN or gate.get('stage')!=source.STAGE
            or gate.get('bundle_id')!=clean.GATE_BUNDLE[:24] or gate.get('source_generation_sha256')!=source.GEN
            or gate.get('source_call_id')!=source.SOURCE_CALL or gate.get('old_global_owner')!=old
            or gate.get('new_model_calls_authorized')!=0 or not isinstance(gate.get('nonce'),str)
            or not re.fullmatch('[0-9a-f]{32}',gate['nonce'])):
        raise RuntimeError('Completed CPU gate grant binding changed')
    return deepcopy(gate)


def claim_successor(owners,config):
    part=config['source_contract'];gate=verify_owners(owners,part)
    if owners.get(GRANT_KEY)is not None:raise RuntimeError('Gen272 successor already granted; never resend')
    owner={'run_id':TARGET,'bundle_id':config['manifest_sha256'][:24],'stage':STAGE,'nonce':uuid.uuid4().hex}
    value={'version':VERSION,'target_run_id':TARGET,'target_manifest_sha256':config['manifest_sha256'],
        'source_contract':deepcopy(part),'prior_global_owner':deepcopy(part['source_old_owner']),
        'cpu_gate_grant':gate,'new_global_owner':owner,'allowance_reset':False,'max_new_controller_calls':814}
    if not owners.put(GRANT_KEY,value,skip_if_exists=True):raise RuntimeError('Gen272 successor claim raced; inspect')
    # Per-source immutable grant fences other compliant successors. CPU endpoint
    # also has max_containers=1. A changed old value fails without releasing any claim.
    verify_owners(owners,part)
    owners.put('global-cpu-owner',owner)
    if owners.get('global-cpu-owner')!=owner:raise RuntimeError('Successor global owner handover uncertain')
    return {'key':GRANT_KEY,'value':value}


def restore_source(state_root,destination):
    origin,meta=source._source(state_root);destination=Path(destination)
    cp=Checkpoints(origin,{'work':destination/'restored/work','m3_runtime':destination/'restored/m3_runtime'},
        lambda:(_ for _ in ()).throw(AssertionError('No source writes')),{'bundle_sha256':source.BUNDLE,'run_id':source.SOURCE_RUN})
    destination.mkdir(parents=True,exist_ok=True);cp.restore()
    path=origin/'generations/00000000000000000272.json'
    shutil.copyfile(path,destination/'generation.json');shutil.copyfile(path.with_suffix('.sha256'),destination/'generation.sha256')
    if source._source(state_root)[1]!=meta:raise RuntimeError('Source tip changed during restore')
    return destination


def execute_clean_boundary(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from .qdrant_service import sidecar,verify_snapshot_database
    from .app import check_scratch_space
    config=validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    if bundle_id!=digest(manifest_path)[:24] or modal.Workspace.from_context().hydrate().name!='vanmmm400':
        raise RuntimeError('Clean-boundary bundle/workspace mismatch')
    endpoint=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if endpoint.object_id!='fu-jFvyrwfnzo3v2gMypEmJzj':raise RuntimeError('CPU endpoint changed')
    source.validate_source_terminal(modal.FunctionCall.from_id(source.SOURCE_CALL).get_call_graph())
    verify_owners(owners,config['source_contract'])
    if owners.get(GRANT_KEY)is not None:raise RuntimeError('Already granted; inspect same call')
    target=contained(state_root,'runs/'+run_id)
    if target.exists() and any(target.iterdir()):raise RuntimeError('Fresh successor namespace required')
    grant=claim_successor(owners,config);success=False
    try:
        with scratch_factory(run_id)as temporary:
            scratch=Path(temporary);check_scratch_space(scratch,manifest)
            root=extract_bundle(resolve_archive(Path(manifest_path).parent,inputs_root),scratch/'root',manifest_path)
            mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
            mutable.mkdir(parents=True);work=scratch/'work';work.mkdir()
            envelope=restore_source(state_root,work/'clean-source');evidence=work/'clean-evidence'
            shutil.copytree(contained(inputs_root,config['evidence_relative']),evidence)
            proof=clean.verified_source(root,envelope,evidence,config['source_contract'])
            source_work=envelope/'restored/work'
            for name in ('helper-rpc','waves'):shutil.copytree(source_work/name,work/name)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):shutil.copyfile(source_work/name,work/name)
            cp=DeltaCheckpoints(target,{'work':work,'m3_runtime':mutable},commit,
                {'bundle_sha256':digest(manifest_path),'run_id':run_id},immutable_references=[{
                    'target_prefix':'work/clean-source/restored/work','checkpoint_path':str(Path(state_root)/'runs'/source.SOURCE_RUN),
                    'generation_sha256':source.GEN,'source_prefix':'work'}])
            with failure_factory(work,cp,scratch/'qdrant/server.log'):
                hit=find_verified_snapshot(manifest,inputs_root,state_root,commit=commit)
                if hit is None:raise RuntimeError('Verified snapshot missing; no reingest')
                with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=manifest['retrieval']['collection']):
                    verify_snapshot_database(manifest)
                    spec=clean.continued_spec(root,manifest_path,work,envelope,evidence,config['source_contract'],authorized=True)
                    write_once(work/'cloud-spec.json',spec)
                    write_once(work/'clean-boundary-ready.json',{'status':'PASS_CLEAN_BOUNDARY_SOURCE',
                        'manifest_sha256':digest(manifest_path),'source_checkpoint_sha256':source.GEN,'grant':grant,
                        'source_usage':proof['controller_baseline'],'provider_calls':0})
                    cp.write('clean_boundary_initialized_before_provider')
                    result=runtime.run_native(root,manifest_path,work/'cloud-spec.json',work,cp.write,
                        max_new_controller_calls=814,allow_materialization=True)
                    result['terminal_telemetry_export']=cp.flush_telemetry()
            success=result.get('status')in ('complete','partial')
            return {'bundle_id':bundle_id,'run_id':run_id,'stage':STAGE,'result':result,'allowance_reset':False,
                'owner_retained_for_inspection':not success}
    finally:
        if success:
            owner=grant['value']['new_global_owner']
            if owners.get('global-cpu-owner')!=owner:raise RuntimeError('Successor owner changed')
            owners.pop('global-cpu-owner')
