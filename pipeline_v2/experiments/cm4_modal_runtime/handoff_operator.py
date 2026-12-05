"""Explicit AG operations over a sealed prepared package; never implicit in prepare."""
from pathlib import Path
from time import perf_counter

from .bundle import digest,read_json,write_once
from .handoff_prepare import inspect_package

APP='coliee-cm4-full-runtime-v1'
INPUTS='coliee-cm4-runtime-input-v1'
STATE='coliee-cm4-runtime-state-v1'
OWNERS='coliee-cm4-runtime-owners-v1'


def client(plan):
    """Check the selected account without changing profiles or printing secrets."""
    import modal
    from modal.config import _profile
    if _profile!=plan['profile']:
        raise RuntimeError('Select the profile in the prepared plan before AG operations')
    if (modal.Workspace.from_context().hydrate().name!=plan['workspace']
            or modal.environments.Environment.from_name(plan['environment']).hydrate().name!=plan['environment']):
        raise RuntimeError('Prepared workspace/environment differs')
    return modal


def _directory(package):
    directory=Path(package).resolve()/'execution'
    if directory.is_symlink()or not directory.resolve().is_relative_to(Path(package).resolve()):
        raise ValueError('Execution journal symlink or escape forbidden')
    directory.mkdir(exist_ok=True)
    return directory


def _local_item(package,item):
    path=Path(item['local_path'])
    if not path.is_absolute():path=Path(package)/path
    if path.is_symlink()or not path.resolve().is_relative_to(Path(package).resolve()):
        raise ValueError('Upload file escaped prepared package')
    if path.stat().st_size!=item['bytes']or digest(path)!=item['sha256']:
        raise ValueError('Prepared upload file changed')
    return path


def _missing_errors(modal):
    types=[FileNotFoundError]
    other=getattr(getattr(modal,'exception',None),'NotFoundError',None)
    if isinstance(other,type)and issubclass(other,Exception):types.append(other)
    return tuple(types)


def _remote_identical(volume,item,modal):
    from hashlib import sha256
    h=sha256();size=0
    try:
        for chunk in volume.read_file(item['remote_path']):
            size+=len(chunk)
            if size>item['bytes']:raise RuntimeError('Existing remote upload has different bytes')
            h.update(chunk)
    except _missing_errors(modal):return False
    if size!=item['bytes']or h.hexdigest()!=item['sha256']:
        raise RuntimeError('Existing remote upload differs; never overwrite it')
    return True


def upload(package,root=None):
    plan=inspect_package(package,root=root,require_worktree=True)
    modal=client(plan);directory=_directory(package)
    volume=modal.Volume.from_name(INPUTS,environment_name=plan['environment'])
    for index,item in enumerate(plan['upload_items'],1):
        source=_local_item(package,item)
        receipt=directory/f'upload-result-{index:04d}.json'
        admission=directory/f'upload-admission-{index:04d}.json'
        if receipt.exists():
            if read_json(receipt).get('item')!=item:raise RuntimeError('Foreign upload receipt')
            continue
        # A shared immutable bundle can already exist from another package.
        # Its bytes, not file existence alone, authorize reuse/reconciliation.
        if _remote_identical(volume,item,modal):
            if admission.exists()and read_json(admission).get('item')!=item:
                raise RuntimeError('Foreign upload admission')
            write_once(receipt,{'item':item,'status':'VERIFIED_REMOTE_BYTES','model_calls':0})
            continue
        if admission.exists():raise RuntimeError('Prior upload uncertain; preserve admission, do not resend')
        write_once(admission,{'item':item,'model_calls':0,'state':'upload_outcome_may_be_unknown'})
        started=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:
                batch.put_file(str(source),'/'+item['remote_path'])
        except BaseException as exc:
            write_once(directory/f'upload-failure-{index:04d}.json',
                {'item':item,'error_type':type(exc).__name__,'overwrite_authorized':False})
            raise
        write_once(receipt,{'item':item,'status':'UPLOADED','elapsed_seconds':perf_counter()-started,'model_calls':0})
    return {'status':'UPLOADED','files':len(plan['upload_items']),'bytes':plan['upload_bytes'],
            'bundle_id':plan['bundle_id'],'model_calls':0}


def _cpu(modal,plan):
    function=modal.Function.from_name(APP,'execute',environment_name=plan['environment']).hydrate()
    expected=plan['execution_target']['function_ids']['cpu']
    if function.object_id!=expected:raise RuntimeError('Prepared CPU function identity differs')
    return function


def _preflight(owners,plan,package):
    stage=plan['stage']
    if stage=='rehearsal':
        if plan['model_calls_authorized']!=0:raise RuntimeError('CPU rehearsal cannot authorize model calls')
        if owners.get('global-cpu-owner')is not None:raise RuntimeError('CPU campaign owner still held; do not clear it')
    elif stage in ('retrieval-compare-retry','retrieval-compare-pin-retry'):
        if stage=='retrieval-compare-pin-retry':
            from pipeline_v2.deployments.modal_cm4_runtime import matched_pin_retry_service as service
        else:
            from pipeline_v2.deployments.modal_cm4_runtime import matched_retry_service as service
        config=read_json(Path(package)/'launch.json')
        service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
        if owners.get('global-cpu-owner')!=service.OLD_OWNER:
            raise RuntimeError('Retained failed T1 owner differs; do not clear it')
        if owners.get(service.GRANT_KEY)is not None:raise RuntimeError('T1 retry already admitted; collect saved call')
    elif stage in ('retrieval-compare','attribution-query-compare','attribution-query-supplement'):
        if stage in ('attribution-query-compare','attribution-query-supplement'):
            from pipeline_v2.deployments.modal_cm4_runtime import query_compare_service as service
        else:
            from pipeline_v2.deployments.modal_cm4_runtime import matched_service as service
        config=read_json(Path(package)/'launch.json')
        service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
        if owners.get('global-cpu-owner')is not None:raise RuntimeError('CPU owner held; do not clear it')
        if owners.get(service.GRANT_KEY)is not None:raise RuntimeError('Matched diagnostic already admitted; collect saved call')
    elif stage=='paid-run-adopt':
        from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service
        config=read_json(Path(package)/'launch.json')
        service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
        service.verify_owner(owners,config['adoption_contract'])
        if owners.get(service.adoption_fence(config))is not None:raise RuntimeError('Paid run already adopted; collect existing call')
    elif stage in('survey-b-resume','live-checkpoint','live-checkpoint-retry'):
        if stage=='live-checkpoint-retry':
            from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as service
        elif stage=='live-checkpoint':
            from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_service as service
        else:
            from pipeline_v2.deployments.modal_cm4_runtime import survey_b_resume_service as service
        config=read_json(Path(package)/'launch.json')
        service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
        service.verify_owner(owners,config['source_contract'])
        if owners.get(service.FENCE)is not None or owners.get(service.grant_key(config['source_contract']))is not None:
            raise RuntimeError('Survey successor already admitted; never submit another call')
    elif stage=='query-replay-retry':
        from pipeline_v2.deployments.modal_cm4_runtime import query_replay_retry_service as service
        config=read_json(Path(package)/'launch.json')
        service.inspect_predecessor(config,owners,current_invocation='metadata-only')
        if owners.get(service.FENCE)is not None:raise RuntimeError('Retry already admitted; collect saved call')
    elif stage=='query-replay':
        from pipeline_v2.deployments.modal_cm4_runtime import query_replay_service as service
        service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners)
        if owners.get('global-cpu-owner')is not None:raise RuntimeError('CPU owner held; do not clear it')
        if owners.get(service.FENCE)is not None:raise RuntimeError('Query replay already admitted; collect saved call')
    elif stage=='catalog-recovery':
        from pipeline_v2.deployments.modal_cm4_runtime import catalog_recovery_service as service
        service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners)
    elif stage=='fresh-case':
        from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
        config=read_json(Path(package)/'launch.json')
        service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
        if owners.get('global-cpu-owner')is not None:raise RuntimeError('CPU campaign owner still held; do not clear it')
        if owners.get(service.GRANT_KEY)is not None:raise RuntimeError('Fresh case already admitted')
    else:raise RuntimeError('No submit authorization for this prepared stage')


def _admission(plan):
    return {'bundle_id':plan['bundle_id'],'run_id':plan['target_run_id'],'stage':plan['stage'],
        'manifest_sha256':plan['manifest_sha256'],'config_relative':plan['config_relative'],
        'config_sha256':plan['config_sha256'],'model_calls_authorized':plan['model_calls_authorized'],
        'allowance_reset':False,'spawn_outcome':'unknown_until_call_id_saved'}


def _old_provider_bytes(root,service):
    """Read reviewed predecessor bytes from its sealed local overlay only."""
    import tarfile
    from hashlib import sha256
    name='pipeline_v2/experiments/cm4_modal_runtime/compute/providers.py'
    for path in sorted((Path(root)/'cache/cm4-prepared').glob('*/bundle/manifest.json')):
        if digest(path)!=service.OLD_MANIFEST:continue
        manifest=read_json(path);layer=manifest['layer']
        archive=path.parent/'overlay.tar'
        if digest(archive)!=layer['overlay_sha256']:raise RuntimeError('Old sealed overlay hash differs')
        if manifest['code'].get(name)!=service.OLD_PROVIDER_SHA:raise RuntimeError('Old provider declaration differs')
        with tarfile.open(archive) as tar:
            members=[m for m in tar.getmembers()if m.name==name]
            if len(members)!=1 or not members[0].isfile() or members[0].size>65536:
                raise RuntimeError('Old provider archive member differs')
            raw=tar.extractfile(members[0]).read()
        if sha256(raw).hexdigest()!=service.OLD_PROVIDER_SHA:raise RuntimeError('Old provider bytes differ')
        return raw
    raise RuntimeError('Sealed predecessor local bundle is required for pin retry proof')


def _remote_failure_state(modal,volume,run,failure):
    from pathlib import PurePosixPath
    from modal.volume import FileEntryType
    prefix='runs/'+run
    paths=sorted(PurePosixPath(e.path.lstrip('/')).relative_to(prefix).as_posix()
                 for e in volume.iterdir(prefix,recursive=True)if e.type==FileEntryType.FILE)
    if paths!=[failure]:raise RuntimeError('Unexpected original T1 state; no retry')
    return {'paths':paths,'failure':read_json_bytes(_bounded_remote_read(volume,prefix+'/'+failure,65536))}


def _bounded_remote_read(volume,path,limit):
    parts=[];size=0
    for chunk in volume.read_file(path):
        size+=len(chunk)
        if size>limit:raise RuntimeError('Predecessor evidence exceeds declared size')
        parts.append(chunk)
    return b''.join(parts)


def _remote_pin_state(volume,service,provider):
    from hashlib import sha256
    from pathlib import PurePosixPath
    from modal.volume import FileEntryType
    prefix='runs/'+service.prior.RUN
    paths=sorted(PurePosixPath(e.path.lstrip('/')).relative_to(prefix).as_posix()
                 for e in volume.iterdir(prefix,recursive=True)if e.type==FileEntryType.FILE)
    generations=[];blobs={}
    for i,pin in enumerate(service.GENERATION_PINS,1):
        stem=prefix+f'/generations/{i:020d}'
        raw=_bounded_remote_read(volume,stem+'.json',65536)
        seal=_bounded_remote_read(volume,stem+'.sha256',128).decode().strip()
        if sha256(raw).hexdigest()!=pin or seal!=pin:raise RuntimeError('Pinned predecessor generation differs')
        generations.append({'raw_hex':raw.hex(),'seal':seal})
        for record in read_json_bytes(raw)['files'].values():
            h=record['sha256'];size=record['bytes']
            if len(h)!=64 or any(c not in '0123456789abcdef'for c in h)or type(size)is not int or not 0<=size<=16777216:
                raise RuntimeError('Invalid pinned blob reference')
            if h not in blobs:blobs[h]=_bounded_remote_read(volume,prefix+'/blobs/'+h,size).hex()
    return {'paths':paths,'generations':generations,'blobs':blobs,
            'failure':read_json_bytes(_bounded_remote_read(volume,prefix+'/'+service.FAILURE,65536)),
            'provider_source_hex':provider.hex()}


def _remote_ready(modal,plan,package,function):
    owners=modal.Dict.from_name(OWNERS,environment_name=plan['environment'])
    _preflight(owners,plan,package)
    volume=modal.Volume.from_name(STATE,environment_name=plan['environment'])
    if plan['stage']in('catalog-recovery','query-replay','query-replay-retry'):
        from . import catalog_recovery as core
        names=sorted(Path(item.path).name for item in volume.iterdir('runs/'+core.SOURCE_RUN+'/generations')
                     if Path(item.path).suffix=='.json')
        if not names or names[-1]!=f'{core.SOURCE_ORDINAL:020d}.json':raise RuntimeError('Paid source head ordinal changed')
        prefix='runs/'+core.SOURCE_RUN+'/generations/'+names[-1]
        raw=_bounded_remote_read(volume,prefix,16777216)
        seal=_bounded_remote_read(volume,prefix[:-5]+'.sha256',128).decode().strip()
        from hashlib import sha256
        if sha256(raw).hexdigest()!=core.SOURCE_HEAD or seal!=core.SOURCE_HEAD:
            raise RuntimeError('Paid source head seal changed')
    if plan['stage']in('retrieval-compare','retrieval-compare-retry','retrieval-compare-pin-retry','attribution-query-compare','attribution-query-supplement'):
        from hashlib import sha256
        if plan['stage']in ('attribution-query-compare','attribution-query-supplement'):
            from .query_attribution_compare import SOURCE_RUN,SOURCE_BUNDLE,SOURCE_REVIEW_SHA
            marker=owners.get('independent-case-terminal:'+SOURCE_RUN)
            if(not isinstance(marker,dict)or marker.get('status')not in('complete','partial')
                    or marker.get('manifest_sha256')!=SOURCE_BUNDLE
                    or (marker.get('terminal_review')or{}).get('sha256')!=SOURCE_REVIEW_SHA):
                raise RuntimeError('Exact completed comparison source terminal proof missing')
        else:
            from .matched_retrieval import SOURCE_RUN,SOURCE_BUNDLE
        names=sorted(Path(item.path).name for item in volume.iterdir('runs/'+SOURCE_RUN+'/generations')
                     if Path(item.path).suffix=='.json')
        if not names:raise RuntimeError('Original matched source checkpoint missing')
        prefix='runs/'+SOURCE_RUN+'/generations/'+names[-1]
        raw=b''.join(volume.read_file(prefix));seal=b''.join(volume.read_file(prefix[:-5]+'.sha256')).decode().strip()
        if sha256(raw).hexdigest()!=seal or read_json_bytes(raw).get('binding')!={'bundle_sha256':SOURCE_BUNDLE,'run_id':SOURCE_RUN}:
            raise RuntimeError('Original matched source checkpoint binding/seal differs')
    if plan['stage']=='retrieval-compare-pin-retry':
        from pipeline_v2.deployments.modal_cm4_runtime import matched_pin_retry_service as service
        def absent():
            try:list(volume.iterdir('runs/'+service.RUN))
            except _missing_errors(modal):return True
            return False
        def original(config,owners,state_root=None,**kwargs):
            return service.prior.inspect_predecessor(config,owners,
                load_state=lambda:_remote_failure_state(modal,volume,service.prior.base.RUN,service.prior.FAILURE_RELATIVE),
                **kwargs)
        provider=_old_provider_bytes(Path(package).resolve().parents[2],service)
        proof=service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners,
            load_state=lambda:_remote_pin_state(volume,service,provider),
            target_absent=absent,original_inspector=original)
        path=Path(package)/'execution/predecessor-proof.json'
        if path.exists():
            if read_json(path)!=proof:raise RuntimeError('Predecessor proof changed; preserve prior evidence')
        else:write_once(path,proof)
    if plan['stage']=='retrieval-compare-retry':
        from pathlib import PurePosixPath
        from modal.volume import FileEntryType
        from pipeline_v2.deployments.modal_cm4_runtime import matched_retry_service as service
        def load_state():
            prefix='runs/'+service.base.RUN
            paths=[]
            for entry in volume.iterdir(prefix,recursive=True):
                if entry.type==FileEntryType.FILE:
                    name=PurePosixPath(entry.path.lstrip('/')).relative_to(prefix).as_posix()
                    paths.append(name)
                    if name!=service.FAILURE_RELATIVE:raise RuntimeError('Unexpected old T1 state; no retry')
            chunks=[];size=0
            for chunk in volume.read_file(prefix+'/'+service.FAILURE_RELATIVE):
                size+=len(chunk)
                if size>65536:raise RuntimeError('Predecessor failure diagnostic too large')
                chunks.append(chunk)
            return {'paths':sorted(paths),'failure':read_json_bytes(b''.join(chunks))}
        def absent():
            try:list(volume.iterdir('runs/'+service.RUN))
            except _missing_errors(modal):return True
            return False
        proof=service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners,
                                          load_state=load_state,target_absent=absent)
        path=Path(package)/'execution/predecessor-proof.json'
        if path.exists():
            if read_json(path)!=proof:raise RuntimeError('Predecessor proof changed; preserve prior evidence')
        else:write_once(path,proof)
    if plan['stage']=='paid-run-adopt':
        from hashlib import sha256
        from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service
        from . import paid_adoption as adoption
        config=read_json(Path(package)/'launch.json')
        expected_tip=config.get('repair',{}).get('source_tip',adoption.TIP)
        def paid_tip():
            directory='runs/'+plan['target_run_id']+'/generations'
            paths={Path(entry.path).name for entry in volume.iterdir(directory)}
            expected={f'{i:020d}.{suffix}'for i in range(1,expected_tip['ordinal']+1)for suffix in('json','sha256')}
            if paths!=expected:raise RuntimeError('Paid checkpoint has missing/unsealed/unexpected generations')
            path=directory+f'/{expected_tip["ordinal"]:020d}'
            raw=b''.join(volume.read_file(path+'.json'));seal=b''.join(volume.read_file(path+'.sha256')).decode().strip()
            if sha256(raw).hexdigest()!=seal:raise RuntimeError('Paid checkpoint tip seal differs')
            return {'ordinal':expected_tip['ordinal'],'sha256':seal}
        service.inspect_predecessor(config,owners,load_tip=paid_tip)
        stats=function.get_current_stats()
        if stats.backlog or stats.num_running_inputs or stats.num_total_runners:
            raise RuntimeError('CPU endpoint must be idle before paid adoption')
        return
    if plan['stage']=='query-replay-retry':
        from pipeline_v2.deployments.modal_cm4_runtime import query_replay_retry_service as service
        from hashlib import sha256
        def files():
            prefix='runs/'+service.base.RUN+'/'
            result={}
            for item in volume.iterdir(prefix,recursive=True):
                if str(getattr(item.type,'name',item.type))!='FILE':continue
                name=item.path.lstrip('/').removeprefix(prefix)
                raw=_bounded_remote_read(volume,item.path,8*1024**2)
                result[name]={'sha256':sha256(raw).hexdigest(),'bytes':len(raw)}
            return result
        def absent():
            try:list(volume.iterdir('runs/'+service.RUN))
            except _missing_errors(modal):return True
            return False
        service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners,
            load_state=files,target_absent=absent)
    if plan['stage']=='live-checkpoint-retry':
        from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as service
        def absent():
            try:list(volume.iterdir('runs/'+plan['target_run_id']))
            except _missing_errors(modal):return True
            return False
        service.inspect_predecessor(read_json(Path(package)/'launch.json'),owners,target_absent=absent)
    try:existing=list(volume.iterdir('runs/'+plan['target_run_id']))
    except _missing_errors(modal):existing=[]
    if existing:raise RuntimeError('Remote run state already exists; never restart as a new input')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:
        raise RuntimeError('CPU endpoint must be idle before a new submission')


def read_json_bytes(raw):
    import json
    return json.loads(raw)


def preflight(package,root=None):
    """Read-only account/owner/run checks before AG deploys or uploads."""
    plan=inspect_package(package,root=root,require_worktree=True)
    directory=_directory(package)
    if (directory/'admission.json').exists()or(directory/'submission.json').exists():
        raise RuntimeError('Already admitted; use collect instead of deploying/submitting again')
    modal=client(plan);function=_cpu(modal,plan)
    _remote_ready(modal,plan,package,function)
    return {'status':'PASS_REMOTE_PREFLIGHT','run_id':plan['target_run_id'],
            'workspace':plan['workspace'],'environment':plan['environment'],
            'remote_mutations':0,'model_calls':0}


def submit(package,root=None):
    plan=inspect_package(package,root=root,require_worktree=True);directory=_directory(package)
    if (directory/'admission.json').exists()or(directory/'submission.json').exists():
        raise RuntimeError('Package already admitted; collect the saved call, never resubmit')
    for index,item in enumerate(plan['upload_items'],1):
        if read_json(directory/f'upload-result-{index:04d}.json').get('item')!=item:
            raise RuntimeError('Prepared upload is incomplete or has a foreign receipt')
    modal=client(plan);function=_cpu(modal,plan)
    _remote_ready(modal,plan,package,function)
    write_once(directory/'admission.json',_admission(plan))
    call=function.spawn(plan['bundle_id'],plan['target_run_id'],plan['stage'],plan['config_relative']or'')
    call_id=getattr(call,'object_id',None)
    if not isinstance(call_id,str)or not call_id.startswith('fc-'):
        raise RuntimeError('Submission may be unknown; preserve admission and never resend')
    value={'call_id':call_id,'bundle_id':plan['bundle_id'],'run_id':plan['target_run_id'],
           'stage':plan['stage'],'wait_policy':'poll_same_call'}
    write_once(directory/'submission.json',value)
    return value


def _submission(directory,plan):
    if read_json(directory/'admission.json')!=_admission(plan):raise RuntimeError('Foreign saved admission')
    value=read_json(directory/'submission.json')
    expected={'bundle_id':plan['bundle_id'],'run_id':plan['target_run_id'],
              'stage':plan['stage'],'wait_policy':'poll_same_call'}
    if (set(value)!=set(expected)|{'call_id'}or any(value[k]!=v for k,v in expected.items())
            or not isinstance(value['call_id'],str)or not value['call_id'].startswith('fc-')):
        raise RuntimeError('Foreign saved submission')
    return value


def _result(value,plan):
    if not isinstance(value,dict)or value.get('bundle_id')!=plan['bundle_id']or value.get('run_id')!=plan['target_run_id']:
        raise RuntimeError('Foreign CPU result')
    if value.get('stage',plan['stage'])!=plan['stage']:raise RuntimeError('CPU result stage differs')


def collect(package,root=None):
    # Collect remains available after editing the current working tree.
    plan=inspect_package(package,root=root,require_worktree=False);directory=_directory(package)
    sub=_submission(directory,plan);path=directory/'result.json'
    if path.exists():
        saved=read_json(path)
        if (saved.get('submission_sha256')!=digest(directory/'submission.json')
                or saved.get('plan_sha256')!=digest(Path(package)/'plan.json')
                or saved.get('receipt',{}).get('call_id')!=sub['call_id']
                or saved['receipt'].get('request_id')!=plan['target_run_id']):
            raise RuntimeError('Saved result binding differs')
        _result(saved['result'],plan)
        return {'status':'ALREADY_COLLECTED','call_id':sub['call_id'],'result_file':str(path),'model_calls_sent':0}
    modal=client(plan)
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'request_id':plan['target_run_id'],'call_id':sub['call_id']}
    try:
        value=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']),receipt,component='prepared_cpu')
        _result(value,plan)
    except BaseException as exc:
        ordinal=len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{ordinal:04d}.json',
            {'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False})
        raise
    write_once(path,{'result':value,'receipt':receipt,'submission_sha256':digest(directory/'submission.json'),
                     'plan_sha256':digest(Path(package)/'plan.json')})
    return {'status':'COLLECTED','call_id':sub['call_id'],'result_file':str(path),'model_calls_sent':0}
