"""Import a sealed foreign-account checkpoint without resetting campaign budgets."""
from pathlib import Path
import shutil
import tarfile
import uuid

from .checkpoints import Checkpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once

VERSION='cm4-account-migration-launch-v1'
TARGET_RUN='cpu-account-vanmmm400-20261130-01'
SOURCE_GEN='b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014'


def validate_config(config,manifest_hash,run_id):
    keys={'version','target_run_id','manifest_sha256','allow_provider_execution','fresh_case_restart_authorized',
          'source_contract','target_runtime','source_archive_sha256','source_archive_bytes','source_archive_relative',
          'max_new_controller_calls','allow_materialization','source_fence','source_terminal'}
    if (set(config)!=keys or config['version']!=VERSION or config['target_run_id']!=run_id or run_id!=TARGET_RUN
            or config['manifest_sha256']!=manifest_hash or config['allow_provider_execution']is not True
            or config['fresh_case_restart_authorized']is not False or type(config['max_new_controller_calls'])is not int or config['max_new_controller_calls']!=931
            or config['allow_materialization']is not True):
        raise ValueError('Account migration scope differs')
    target=config['target_runtime']
    if target.get('workspace')!='vanmmm400' or target.get('environment')!='main' or target.get('profile')!='vanmmm400':
        raise ValueError('Account migration target differs')
    fence=config['source_fence']
    if (fence.get('status')!='SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED'
            or fence.get('generation_sha256')!=SOURCE_GEN or fence.get('source_workspace')!='aitestvip1'
            or fence.get('source_profile')!='aitestvip1' or fence.get('operator_confirmed_quiescence')is not True
            or fence.get('owner_and_grants_retained')is not True
            or fence.get('source_call_id')!='fc-01M8N28TZ6B67MDT50NG2YKYSP'):
        raise ValueError('Source cancellation/quiescence record differs')
    terminal=config['source_terminal']
    if (terminal.get('status')!='SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED'
            or terminal.get('generation_sha256')!=SOURCE_GEN or terminal.get('source_call_id')!=fence['source_call_id']
            or terminal.get('source_workspace')!=fence['source_workspace']
            or terminal.get('operator_confirmed_quiescence')is not True):
        raise ValueError('Source terminal proof required before target inference')
    statuses=terminal.get('input_statuses')
    allowed={'SUCCESS','FAILURE','INIT_FAILURE','TERMINATED','TIMEOUT'}
    if (not isinstance(statuses,list) or not statuses
            or not any(isinstance(n,dict)and n.get('function_call_id')==fence['source_call_id']for n in statuses)
            or any(not isinstance(n,dict)or n.get('status')not in allowed or not n.get('input_id')for n in statuses)):
        raise ValueError('Terminal proof input graph is absent, foreign or nonterminal')
    for key in ['source_archive_sha256']:
        if not isinstance(config[key],str) or len(config[key])!=64 or any(c not in '0123456789abcdef'for c in config[key]):
            raise ValueError('Invalid source archive digest')
    if type(config['source_archive_bytes'])is not int or config['source_archive_bytes']<=0:
        raise ValueError('Invalid source archive size')
    from .checkpoints import safe_relative
    safe_relative(config['source_archive_relative'])
    if config['source_archive_relative']!='migrations/'+config['source_archive_sha256']+'/source.tar':
        raise ValueError('Source archive path is not bound to its digest')
    return config


def extract_source(archive,destination,expected_hash,expected_bytes):
    """Only regular files; exact generation inventory is validated after unpack."""
    archive,destination=Path(archive),Path(destination)
    if archive.is_symlink() or archive.stat().st_size!=expected_bytes or digest(archive)!=expected_hash:
        raise ValueError('Source archive hash/size differs')
    if destination.exists():raise ValueError('Source extraction requires a fresh directory')
    destination.mkdir(parents=True)
    seen=set();total=0
    allowed={'generation.json','generation.sha256','source-manifest.json','oldwave-manifest.json','target-runtime.json'}
    with tarfile.open(archive,'r:') as stream:
        for member in stream:
            if not member.isfile() or member.name in seen or member.size<0:
                raise ValueError('Nonregular or duplicate source archive member')
            if member.name not in allowed and not member.name.startswith('restored/work/'):
                raise ValueError('Unexpected source archive namespace')
            target=contained(destination,member.name)
            target.parent.mkdir(parents=True,exist_ok=True)
            total+=member.size
            if total>600*1024**2 or len(seen)>=3000:
                raise ValueError('Source archive inventory exceeds pinned scope')
            with stream.extractfile(member) as source,target.open('xb') as output:
                shutil.copyfileobj(source,output,1024**2)
            if target.stat().st_size!=member.size:raise ValueError('Truncated source archive')
            seen.add(member.name)
    if not allowed.issubset(seen):raise ValueError('Source archive metadata missing')
    return destination


def claim_campaign(owners,config,proof):
    # The key is campaign-wide across target run IDs and target code overlays.
    # An empty target Dict does not grant the original campaign caps again.
    key='account-migration-source:'+SOURCE_GEN
    value={'version':VERSION,'source_generation_sha256':SOURCE_GEN,'source_workspace':'aitestvip1',
        'target_workspace':'vanmmm400','target_run_id':config['target_run_id'],
        'target_manifest_sha256':config['manifest_sha256'],'source_contract':config['source_contract'],
        'controller_baseline':proof['controller_baseline'],'allowance_reset':False}
    if not owners.put(key,value,skip_if_exists=True):
        raise RuntimeError('Source campaign already granted a target migration; inspect, never relaunch')
    return {'key':key,'value':value}


def execute_migration(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
                      scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime import account_migration,runtime
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from .recovery_service import carry_helpers
    from .qdrant_service import sidecar,verify_snapshot_database
    from .app import check_scratch_space
    config=validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    target=config['target_runtime']
    if modal.Workspace.from_context().hydrate().name!=target['workspace']:
        raise RuntimeError('CPU is running in a different workspace')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name=target['environment']).hydrate()
    if function.object_id!=target['function_ids']['cpu']:
        raise RuntimeError('CPU endpoint identity differs')
    owner={'run_id':run_id,'bundle_id':bundle_id,'stage':'migrate-account','nonce':uuid.uuid4().hex}
    if not owners.put('global-cpu-owner',owner,skip_if_exists=True):raise RuntimeError('Target CPU owner held')
    success=False
    try:
        with scratch_factory(run_id) as temporary:
            scratch=Path(temporary);check_scratch_space(scratch,manifest)
            root=extract_bundle(resolve_archive(Path(manifest_path).parent,inputs_root),scratch/'root',manifest_path)
            mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
            envelope=extract_source(contained(inputs_root,config['source_archive_relative']),scratch/'source',
                config['source_archive_sha256'],config['source_archive_bytes'])
            if read_json(envelope/'target-runtime.json')!=target:
                raise ValueError('Archived execution target differs')
            proof=account_migration.inspect_source(root,envelope,config['source_contract'])
            state=contained(state_root,'runs/'+run_id)
            if state.exists() and any(state.iterdir()):raise RuntimeError('Target migration state already exists')
            work=scratch/'work';work.mkdir();mutable.mkdir(parents=True)
            source_work=envelope/'restored/work'
            carry_helpers(source_work,work)
            # Keep the complete imported source envelope for subsequent recovery.
            shutil.copytree(envelope,work/'account-source')
            checkpoint=Checkpoints(state,{'work':work,'m3_runtime':mutable},commit,
                {'bundle_sha256':digest(manifest_path),'run_id':run_id})
            with failure_factory(work,checkpoint,scratch/'qdrant/server.log'):
                hit=find_verified_snapshot(manifest,inputs_root,state_root,commit=commit)
                if hit is None:raise RuntimeError('Imported verified snapshot missing; no reingest')
                with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=manifest['retrieval']['collection']):
                    verify_snapshot_database(manifest)
                    spec=account_migration.migrated_spec(root,manifest_path,work,work/'account-source',
                        config['source_contract'],authorized=True)
                    write_once(work/'cloud-spec.json',spec)
                    grant=claim_campaign(owners,config,proof)
                    write_once(work/'account-migration-ready.json',{'status':'PASS_ACCOUNT_MIGRATION_SOURCE',
                        'manifest_sha256':digest(manifest_path),'source_checkpoint_sha256':SOURCE_GEN,
                        'grant':grant,'provider_calls':0})
                    checkpoint.write('account_migration_initialized_before_provider')
                    result=runtime.run_native(root,manifest_path,work/'cloud-spec.json',work,checkpoint.write,
                        max_new_controller_calls=931,allow_materialization=True)
            success=True
            return {'bundle_id':bundle_id,'run_id':run_id,'stage':'migrate-account','result':result,
                'source_workspace':'aitestvip1','target_workspace':'vanmmm400','allowance_reset':False}
    finally:
        if success:
            if owners.get('global-cpu-owner')!=owner:raise RuntimeError('Target owner changed')
            owners.pop('global-cpu-owner')
