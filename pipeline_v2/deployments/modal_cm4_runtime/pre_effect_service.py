"""One-successor campaign grant for the attested gen88 pre-provider abort."""
from pathlib import Path
import shutil
import uuid

from .checkpoints import Checkpoints,safe_relative
from .delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime import pre_effect

VERSION='cm4-pre-effect-launch-v1'
TARGET='cpu-delta-20261130-01'


def validate_config(config,manifest_hash,run_id):
    keys={'version','manifest_sha256','target_run_id','source_contract','evidence_relative',
        'allow_provider_execution','max_new_controller_calls','allow_materialization','fresh_case_restart_authorized'}
    if (set(config)!=keys or config['version']!=VERSION or config['manifest_sha256']!=manifest_hash
            or config['target_run_id']!=run_id or run_id!=TARGET or config['allow_provider_execution']is not True
            or config['max_new_controller_calls']!=903 or config['allow_materialization']is not True
            or config['fresh_case_restart_authorized']is not False):
        raise ValueError('Exact pre-effect launch scope required')
    safe_relative(config['evidence_relative'])
    c=config['source_contract']
    if (c.get('version')!=pre_effect.CONTRACT_VERSION or c.get('source_checkpoint_sha256')!=pre_effect.GEN
            or c.get('source_manifest_sha256')!=pre_effect.BUNDLE or c.get('source_run_id')!=pre_effect.RUN
            or c.get('request_id')!=pre_effect.REQUEST or c.get('source_event_count')!=1696):
        raise ValueError('Exact gen88 source required')
    return config


def claim_successor(owners,config,source_work,proof):
    # Keep the original account-migration grant byte-for-byte; never pop it.
    prior=read_json(Path(source_work)/'account-migration-ready.json')['grant']
    if owners.get(prior['key'])!=prior['value']:
        raise RuntimeError('Original campaign migration grant changed')
    if (prior['value']['target_run_id']!=pre_effect.RUN or prior['value']['target_manifest_sha256']!=pre_effect.BUNDLE
            or prior['value']['allowance_reset']is not False):
        raise RuntimeError('Original campaign grant binding differs')
    key='native-pre-effect:'+pre_effect.GEN
    value={'version':VERSION,'target_run_id':config['target_run_id'],'target_manifest_sha256':config['manifest_sha256'],
        'source_contract':config['source_contract'],'abort_id':pre_effect.abort_fields(proof)['abort']['abort_id'],
        'controller_baseline':proof['controller_baseline'],'allowance_reset':False,'prior_grant':prior}
    if not owners.put(key,value,skip_if_exists=True):
        raise RuntimeError('Gen88 already granted a pre-effect successor; inspect, never relaunch')
    return {'key':key,'value':value}


def restore_source(state_root,destination):
    destination=Path(destination);source=Path(state_root)/'runs'/pre_effect.RUN
    cp=Checkpoints(source,{'work':destination/'restored/work','m3_runtime':destination/'restored/m3_runtime'},
        lambda:(_ for _ in ()).throw(AssertionError('No source commit')),{'bundle_sha256':pre_effect.BUNDLE,'run_id':pre_effect.RUN})
    generations=cp._generations()
    if not generations or int(generations[-1].stem)!=88:raise RuntimeError('Source tip changed; do not rewind')
    path=generations[-1]
    if digest(path)!=pre_effect.GEN or path.with_suffix('.sha256').read_text().strip()!=pre_effect.GEN:
        raise RuntimeError('Source latest seal differs')
    destination.mkdir(parents=True,exist_ok=True)
    cp.restore()  # Verifies every source blob and restores only into empty roots.
    shutil.copyfile(path,destination/'generation.json');shutil.copyfile(path.with_suffix('.sha256'),destination/'generation.sha256')
    return destination


def execute_pre_effect(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from .qdrant_service import sidecar,verify_snapshot_database
    from .app import check_scratch_space
    config=validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    if modal.Workspace.from_context().hydrate().name!='vanmmm400':raise RuntimeError('Wrong workspace')
    endpoint=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if endpoint.object_id!='fu-jFvyrwfnzo3v2gMypEmJzj':raise RuntimeError('CPU endpoint identity differs')
    owner={'run_id':run_id,'bundle_id':bundle_id,'stage':'continue-pre-effect','nonce':uuid.uuid4().hex}
    if not owners.put('global-cpu-owner',owner,skip_if_exists=True):raise RuntimeError('Global CPU owner held')
    success=False
    try:
        with scratch_factory(run_id)as temporary:
            scratch=Path(temporary);check_scratch_space(scratch,manifest)
            root=extract_bundle(resolve_archive(Path(manifest_path).parent,inputs_root),scratch/'root',manifest_path)
            mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
            work=scratch/'work';work.mkdir();mutable.mkdir(parents=True)
            target_state=contained(state_root,'runs/'+run_id)
            if target_state.exists()and any(target_state.iterdir()):raise RuntimeError('Fresh successor namespace required')
            envelope=restore_source(state_root,work/'pre-effect-source')
            evidence=work/'pre-effect-evidence'
            shutil.copytree(contained(inputs_root,config['evidence_relative']),evidence)
            proof=pre_effect.verified_source(root,envelope,evidence,config['source_contract'])
            # Source uses current account's unchanged GPU IDs; CPU code changes
            # are deliberate. Validate all model/config pins before a provider.
            from pipeline_v2.experiments.cm4_modal_runtime.account_migration import validate_target
            validate_target(root,proof['execution_target'])
            source_work=envelope/'restored/work'
            for name in ('helper-rpc','waves'):shutil.copytree(source_work/name,work/name)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):shutil.copyfile(source_work/name,work/name)
            checkpoint=DeltaCheckpoints(target_state,{'work':work,'m3_runtime':mutable},commit,
                {'bundle_sha256':digest(manifest_path),'run_id':run_id},immutable_references=[{
                    'target_prefix':'work/pre-effect-source/restored/work',
                    'checkpoint_path':str(Path(state_root)/'runs'/pre_effect.RUN),
                    'generation_sha256':pre_effect.GEN,'source_prefix':'work'}])
            with failure_factory(work,checkpoint,scratch/'qdrant/server.log'):
                hit=find_verified_snapshot(manifest,inputs_root,state_root,commit=commit)
                if hit is None:raise RuntimeError('Verified snapshot missing; no reingest')
                with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=manifest['retrieval']['collection']):
                    verify_snapshot_database(manifest)
                    spec=pre_effect.continued_spec(root,manifest_path,work,envelope,evidence,config['source_contract'],authorized=True)
                    write_once(work/'cloud-spec.json',spec)
                    grant=claim_successor(owners,config,source_work,proof)
                    write_once(work/'pre-effect-ready.json',{'status':'PASS_PRE_EFFECT_CONTINUATION_SOURCE',
                        'manifest_sha256':digest(manifest_path),'source_checkpoint_sha256':pre_effect.GEN,'grant':grant,'provider_calls':0})
                    checkpoint.write('pre_effect_source_initialized_before_provider')
                    result=runtime.run_native(root,manifest_path,work/'cloud-spec.json',work,checkpoint.write,
                        max_new_controller_calls=903,allow_materialization=True)
                    result['terminal_telemetry_export']=checkpoint.flush_telemetry()
            success=True
            return {'bundle_id':bundle_id,'run_id':run_id,'stage':'continue-pre-effect','result':result,'allowance_reset':False}
    finally:
        if success:
            if owners.get('global-cpu-owner')!=owner:raise RuntimeError('Successor owner changed')
            owners.pop('global-cpu-owner')
