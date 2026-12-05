"""Shared authenticated re-entry for fresh cases and the survey B successor."""
from copy import deepcopy
from pipeline_v2.agent_harness.contracts import fingerprint
from pathlib import Path
import shutil

from .delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart


def terminal_marker(owners,config,kind):
    if kind in('live-checkpoint','live-checkpoint-retry'):return None
    if kind=='catalog-recovery':
        from .catalog_recovery_service import FENCE
        marker=owners.get(FENCE+':terminal')
        expected={'manifest_sha256':config['manifest_sha256'],'run_id':config['target_run_id']}
    elif kind=='survey-resume':
        from .survey_b_resume_service import tip
        from pipeline_v2.experiments.cm4_modal_runtime.survey_b_resume import SOURCE_RUN
        marker=owners.get('survey-b-resume-terminal:'+SOURCE_RUN)
        expected={'target_run_id':config['target_run_id'],'manifest_sha256':config['manifest_sha256'],
                  'source_tip':tip(config['source_contract'])}
    elif 'survey_ab'in config:
        from pipeline_v2.experiments.cm4_modal_runtime import survey_ab
        marker=owners.get(survey_ab.terminal_key(config['survey_ab']['arm']))
        expected={'manifest_sha256':config['manifest_sha256'],'survey_ab':config['survey_ab']}
    else:
        marker=owners.get('independent-case-terminal:'+config['target_run_id'])
        expected={'manifest_sha256':config['manifest_sha256'],'run_id':config['target_run_id']}
    if marker is not None and (not isinstance(marker,dict)
            or set(marker)!=set(expected)|{'status','terminal_review'}
            or any(marker.get(k)!=v for k,v in expected.items())
            or marker.get('status')not in('complete','partial')):
        raise RuntimeError('Existing terminal marker has foreign binding')
    return marker


def finish_fresh(owners,config,grant,result):
    """Durable terminal marker before release; replay cannot pop a later owner."""
    if (result.get('status')not in('complete','partial')or result.get('error')
            or result.get('unknown_cost',{}).get('input_tokens')
            or result.get('unknown_cost',{}).get('output_tokens')):return False
    owner=grant['value']['owner']
    if 'survey_ab'in config:
        from pipeline_v2.experiments.cm4_modal_runtime import survey_ab
        key=survey_ab.terminal_key(config['survey_ab']['arm'])
        if owners.get(key)is None and owners.get('global-cpu-owner')!=owner:
            raise RuntimeError('Fresh owner changed before terminal marker')
        clean=survey_ab.finish(owners,config,result)
    else:
        key='independent-case-terminal:'+config['target_run_id']
        marker={'manifest_sha256':config['manifest_sha256'],'run_id':config['target_run_id'],
                'status':result['status'],'terminal_review':deepcopy(result.get('terminal_review'))}
        if owners.get(key)is None and owners.get('global-cpu-owner')!=owner:
            raise RuntimeError('Fresh owner changed before terminal marker')
        if not owners.put(key,marker,skip_if_exists=True)and owners.get(key)!=marker:
            raise RuntimeError('Fresh terminal marker differs')
        clean=True
    if clean and owners.get('global-cpu-owner')==owner:owners.pop('global-cpu-owner')
    return clean


def execute(kind,bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
            scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    import modal
    from . import fresh_case_service,survey_b_resume_service,live_checkpoint_service,live_checkpoint_retry_service,catalog_recovery_service,query_replay_service,query_replay_retry_service
    from .qdrant_service import sidecar,verify_snapshot_database
    from .app import check_scratch_space
    from pipeline_v2.experiments.cm4_modal_runtime import runtime,fresh_case,survey_b_resume
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    if kind not in('fresh','survey-resume','live-checkpoint','live-checkpoint-retry','catalog-recovery','query-replay','query-replay-retry'):raise ValueError('Unsupported restart service')
    service={'fresh':fresh_case_service,'survey-resume':survey_b_resume_service,
        'live-checkpoint':live_checkpoint_service,'live-checkpoint-retry':live_checkpoint_retry_service,
        'catalog-recovery':catalog_recovery_service,'query-replay':query_replay_service,
        'query-replay-retry':query_replay_retry_service}[kind]
    config=service.validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    if bundle_id!=digest(manifest_path)[:24]or modal.Workspace.from_context().hydrate().name!='vanmmm400':
        raise RuntimeError('Restart bundle/workspace differs')
    endpoint=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if endpoint.object_id!=fresh_case.FUNCTION_IDS['cpu']:raise RuntimeError('CPU endpoint differs')
    terminal_proof=terminal_marker(owners,config,kind)
    identity=worker_restart.runtime_identity()
    if kind in('fresh','query-replay'):grant,restarting=service.claim(owners,config,bundle_id,invocation=identity)
    elif kind=='query-replay-retry':
        grant,restarting=service.claim(owners,config,bundle_id,invocation=identity,state_root=state_root)
    elif kind in('live-checkpoint-retry','catalog-recovery'):
        grant,restarting=service.claim(owners,config,invocation=identity,state_root=state_root)
    else:grant,restarting=service.claim(owners,config,invocation=identity)
    target=contained(state_root,'runs/'+run_id)
    if target.exists()and any(target.iterdir())and not restarting:
        raise RuntimeError('State exists without authenticated re-entry')
    with scratch_factory(run_id)as directory:
        scratch=Path(directory);check_scratch_space(scratch,manifest)
        root=extract_bundle(resolve_archive(Path(manifest_path).parent,inputs_root),scratch/'root',manifest_path)
        mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
        if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
        mutable.mkdir(parents=True);work=scratch/'work';work.mkdir()
        cp=DeltaCheckpoints(target,{'work':work,'m3_runtime':mutable},commit,
            {'bundle_sha256':digest(manifest_path),'run_id':run_id})
        if restarting:
            key=grant['key']if kind in('fresh','query-replay','query-replay-retry')else service.FENCE
            cp.recover_interrupted_publication(worker_restart.takeover_proof(owners,key,identity,cp.binding))
            cp.restore()
        if kind=='fresh':
            spec=fresh_case.make_spec(root,manifest_path,work,authorized=True)
            fresh_case.validate_spec(spec,manifest,root,work,allow_execution=True)
            ready_name='fresh-case-ready.json'
            ready={'status':'PASS_FRESH_CASE_SOURCE','query_contract':fresh_case.contract(),
                'manifest_sha256':digest(manifest_path),'grant':grant,'provider_calls':0}
        elif kind in('query-replay','query-replay-retry'):
            from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core
            source_work=service.restore_source(state_root,scratch/'source',config['source_contract'])
            source_manifest=contained(inputs_root,'bundles/'+core.SOURCE_BUNDLE[:24]+'/manifest.json')
            part={'contract':config['source_contract'],'source_work':str(source_work),
                  'source_manifest_path':str(source_manifest)}
            spec=core.make_spec(root,manifest_path,work,part,authorized=True)
            core.validate_spec(spec,manifest,root,work,allow_execution=True)
            ready_name='query-replay-ready.json'
            ready={'status':'PASS_QUERY_REPLAY_SOURCE','manifest_sha256':digest(manifest_path),
                'source_contract_sha256':fingerprint(config['source_contract']),'grant':grant}
        elif kind=='catalog-recovery':
            from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as core
            source_work=service.restore_source(state_root,scratch/'source',config['source_contract'])
            source_manifest=contained(inputs_root,'bundles/'+core.SOURCE_BUNDLE[:24]+'/manifest.json')
            part={'contract':config['source_contract'],'source_work':str(source_work),
                  'source_m3':str(scratch/'source/m3_runtime'),'source_manifest_path':str(source_manifest)}
            spec=core.make_spec(root,manifest_path,work,part,authorized=True)
            core.validate_spec(spec,manifest,root,work,allow_execution=True)
            ready_name='catalog-recovery-ready.json'
            ready={'status':'PASS_CATALOG_RECOVERY_SOURCE','manifest_sha256':digest(manifest_path),
                   'source_contract_sha256':fingerprint(config['source_contract']),'grant':grant}
        elif kind in('live-checkpoint','live-checkpoint-retry'):
            from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
            source_work=service.restore_source(state_root,scratch/'source',config['source_contract'])
            source_m3=scratch/'source/m3_runtime'
            source_manifest=contained(inputs_root,'bundles/'+core.SOURCE_BUNDLE[:24]+'/manifest.json')
            core.inspect_source(root,source_work,source_m3,source_manifest,config['source_contract'])
            spec=core.make_spec(root,manifest_path,work,source_work,source_m3,source_manifest,
                config['source_contract'],authorized=True)
            core.validate_spec(spec,manifest,root,work,allow_execution=True)
            ready_name='live-checkpoint-ready.json'
            ready={'status':'PASS_LIVE_CHECKPOINT_SOURCE','manifest_sha256':digest(manifest_path),
                'source_contract':config['source_contract'],'grant':grant}
            if kind=='live-checkpoint-retry':ready['retry_lineage']=service.lineage(config)
        else:
            source_work=service.restore_source(state_root,scratch/'source',config['source_contract'])
            source_manifest=contained(inputs_root,'bundles/'+survey_b_resume.SOURCE_BUNDLE_SHA[:24]+'/manifest.json')
            survey_b_resume.inspect_source(root,source_work,source_manifest,config['source_contract'])
            spec=survey_b_resume.make_spec(root,manifest_path,work,source_work,config['source_contract'],
                authorized=True,source_manifest_path=source_manifest)
            survey_b_resume.validate_spec(spec,manifest,root,work,allow_execution=True)
            ready_name='survey-b-resume-ready.json'
            ready={'status':'PASS_SURVEY_B_RESUME_SOURCE','manifest_sha256':digest(manifest_path),
                'source_contract':config['source_contract'],'grant':grant}
        for name,value in (('cloud-spec.json',spec),(ready_name,ready)):
            path=work/name
            if path.exists():
                if read_json(path)!=value:raise RuntimeError('Restored service/spec binding differs: '+name)
            else:write_once(path,value)
        saved=work/'service-native-result.json'
        with failure_factory(work,cp,scratch/'qdrant/server.log'):
            if saved.exists():result=read_json(saved)
            else:
                terminal=next((work/name for name in ('native-result.json','worker-terminal-result.json')
                    if (work/name).exists()),None)
                if terminal_proof is not None and terminal is None:
                    raise RuntimeError('Terminal marker requires a durable saved result; no provider restart')
                if terminal is not None:result=read_json(terminal)
                else:
                    generation_error=None
                    if kind in('query-replay','query-replay-retry'):
                        generation_error=_run_query_generations(core,root,manifest,work,part,cp,mutable)
                    if generation_error is not None:
                        result=service.generation_failure(work,generation_error)
                        write_once(work/'worker-terminal-result.json',result)
                    else:
                        result=_execute_native_review(root,manifest_path,manifest,work,cp,scratch,
                            inputs_root,state_root,commit,config,restarting)
                _checkpoint_service_result(work,cp,result)
        if terminal_proof is not None and (result.get('status')!=terminal_proof['status']
                or result.get('terminal_review')!=terminal_proof['terminal_review']
                or result.get('error') or result.get('unknown_cost',{}).get('input_tokens')
                or result.get('unknown_cost',{}).get('output_tokens')):
            raise RuntimeError('Saved result differs from the terminal marker')
        clean=(finish_fresh(owners,config,grant,result)if kind=='fresh'else service.finish(owners,config,grant,result))
        if kind=='fresh':
            return {'bundle_id':bundle_id,'run_id':run_id,'stage':service.STAGE,'result':result,
                **({'survey_ab':config['survey_ab']}if'survey_ab'in config else{}),
                'independent_case':True,'imported_events':0,'owner_retained_for_inspection':not clean}
        return {'bundle_id':bundle_id,'run_id':run_id,'stage':service.STAGE,'source_contract':config['source_contract'],
            'result':result,'owner_retained_for_inspection':not clean,'allowance_reset':False,
            **({'retry_lineage':service.lineage(config)}if kind=='live-checkpoint-retry'else{})}


def _run_query_generations(core,root,manifest,work,part,cp,mutable,**hooks):
    """Track coordinator writes only; native review activates its own registry."""
    from pipeline_v2.checkpoint_tracking import Registry,activate
    if cp.head is None:cp.write('service_initialized_before_query_regeneration')
    registry=Registry({'work':work,'m3_runtime':mutable})
    def checkpoint(reason):
        with registry.barrier()as changes:cp.write(reason,changes=changes)
    with activate(registry):
        try:core.run_generations(root,manifest,work,part,checkpoint,**hooks)
        except Exception as exc:
            # A failed writer/publication cannot safely publish a failure result.
            # Keep the original exception instead of masking it with a poisoned write.
            if cp.failed or registry.failed:raise
            return exc
    return None


def _checkpoint_service_result(work,cp,result):
    result['terminal_telemetry_export']=cp.flush_telemetry()
    write_once(work/'service-native-result.json',result)
    files=['work/service-native-result.json']
    if(work/'worker-terminal-result.json').is_file():files.append('work/worker-terminal-result.json')
    cp.write('service_result_before_owner_release',changes={
        'files':files,'databases':[],'stores':[],'writer_quiescent':True})


def _execute_native_review(root,manifest_path,manifest,work,cp,scratch,inputs_root,state_root,commit,config,restarting):
    from .qdrant_service import sidecar,verify_snapshot_database
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    hit=find_verified_snapshot(manifest,inputs_root,state_root,commit=commit)
    if hit is None:raise RuntimeError('Existing verified full snapshot missing; no reingest')
    with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=manifest['retrieval']['collection']):
        verify_snapshot_database(manifest)
        if cp.head is None:cp.write('service_initialized_before_provider')
        return runtime.run_native(root,manifest_path,work/'cloud-spec.json',work,cp.write,
            max_new_controller_calls=config['max_new_controller_calls'],allow_materialization=True,
            restart_worker=restarting)
