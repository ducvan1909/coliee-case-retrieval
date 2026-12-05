"""One local, content-addressed preparation of code overlay and a closed AG plan.

No remote import, deployment, upload or provider execution is performed here.
Inherited data hashes are preserved; they are fully verified at cloud extraction.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

from .archive_reference import reference
from .bundle import (_code_or_config, contained, digest, prepare_update, read_json,
                     safe_relative, selected_files, write_once)

REQUEST_VERSION='cm4-prepare-request-v1'
PLAN_VERSION='cm4-handoff-plan-v1'
VERSION='cm4-handoff-package-v1'
DEFAULT_BASE='cache/cm4-modal-bundle-20261129-131326/manifest.json'
DEFAULT_BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
DEFAULT_REUSE='5ac3a7ee7e9d0cf687f34730'
STAGES=('rehearsal','fresh-case','survey-b-resume','live-checkpoint','live-checkpoint-retry','paid-run-adopt','retrieval-compare','retrieval-compare-retry','retrieval-compare-pin-retry','attribution-query-compare','attribution-query-supplement','catalog-recovery','query-replay','query-replay-retry')
ARTIFACTS=('bundle/manifest.json','bundle/base-manifest.json','bundle/overlay.tar',
    'bundle/archive-source.json','bundle/archive-reference.json','request.json',
    'metadata.json','plan.json','plan.sha256','commands.json')


def _encoded(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()


def _hash(value):return sha256(_encoded(value)).hexdigest()


def _identifier(value):
    if not isinstance(value,str)or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',value):
        raise ValueError('Safe finite run identifier required')
    return value


def _hex(value,length=64):
    return isinstance(value,str)and re.fullmatch('[0-9a-f]{'+str(length)+'}',value)is not None


def _path(root,value):
    if not isinstance(value,str)or not value:raise ValueError('Explicit local path required')
    path=Path(value)
    if not path.is_absolute():path=Path(root)/path
    if path.is_symlink():raise ValueError('Preparation input symlink forbidden')
    return path.resolve()


def _file(package,name):
    return contained(package,name)


def _default_request():
    return {'version':REQUEST_VERSION,'base_manifest':DEFAULT_BASE,
        'base_manifest_sha256':DEFAULT_BASE_SHA,'reuse_archive_bundle_id':DEFAULT_REUSE,
        'profile':'vanmmm400','workspace':'vanmmm400','environment':'main',
        'stage':'rehearsal','run_id':None,'launch_template':None}


def consolidated_request(root):
    """Freeze a local fresh launch template, never admission or execution."""
    from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
    value=_default_request()
    value.update(stage='fresh-case',run_id=service.RUN,
                 launch_template=service.launch(DEFAULT_BASE_SHA))
    root=Path(root).resolve()
    path=contained(root,'cache/cm4-consolidated-fresh-request-v6.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing consolidated request differs; preserve it')
    else:write_once(path,value)
    return path


def matched_request(root):
    from pipeline_v2.deployments.modal_cm4_runtime import matched_service
    value=_default_request()
    value.update(stage=matched_service.STAGE,run_id=matched_service.RUN,
                 launch_template=matched_service.launch(DEFAULT_BASE_SHA))
    path=contained(Path(root).resolve(),'cache/cm4-matched-retrieval-request-v1.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing matched request differs; preserve it')
    else:write_once(path,value)
    return path


def query_comparison_request(root):
    from pipeline_v2.deployments.modal_cm4_runtime import query_compare_service as service
    value=_default_request()
    value.update(stage=service.STAGE,run_id=service.RUN,launch_template=service.launch(DEFAULT_BASE_SHA))
    path=contained(Path(root).resolve(),'cache/cm4-attribution-query-supplement-request-v2.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing query comparison request differs')
    else:write_once(path,value)
    return path


def matched_retry_request(root):
    from pipeline_v2.deployments.modal_cm4_runtime import matched_retry_service as service
    value=_default_request()
    value.update(stage=service.STAGE,run_id=service.RUN,launch_template=service.launch(DEFAULT_BASE_SHA))
    path=contained(Path(root).resolve(),'cache/cm4-matched-relocation-retry-request-v1.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing relocation retry request differs')
    else:write_once(path,value)
    return path


def matched_pin_retry_request(root):
    from pipeline_v2.deployments.modal_cm4_runtime import matched_pin_retry_service as service
    value=_default_request()
    value.update(stage=service.STAGE,run_id=service.RUN,launch_template=service.launch(DEFAULT_BASE_SHA))
    path=contained(Path(root).resolve(),'cache/cm4-matched-pin-retry-request-v1.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing pin retry request differs')
    else:write_once(path,value)
    return path


def _request(root,request_path):
    value=_default_request()
    if request_path is not None:
        supplied=read_json(_path(root,str(request_path)))
        if not isinstance(supplied,dict)or set(supplied)-set(value):raise ValueError('Unknown preparation request fields')
        value.update(supplied)
    if value['version']!=REQUEST_VERSION or value['stage']not in STAGES:
        raise ValueError('Unsupported preparation version or stage')
    if (value['profile'],value['workspace'],value['environment'])!=('vanmmm400','vanmmm400','main'):
        raise ValueError('Only the current pinned workspace/profile/environment is supported')
    if not _hex(value['base_manifest_sha256'])or not _hex(value['reuse_archive_bundle_id'],24):
        raise ValueError('Exact base SHA and uploaded archive ID required')
    base=_path(root,value['base_manifest'])
    if digest(base)!=value['base_manifest_sha256']:raise ValueError('Base manifest changed')
    # Path is provenance, but stays root-relative when possible for portability.
    value['base_manifest']=base.relative_to(root).as_posix()if base.is_relative_to(root)else str(base)
    template=value.pop('launch_template')
    if isinstance(template,str):template=read_json(_path(root,template))
    if value['stage']=='rehearsal':
        if template is not None:raise ValueError('Rehearsal cannot carry a provider launch template')
    elif not isinstance(template,dict):raise ValueError('Provider stages require an explicit approved launch template')
    if value['run_id']is not None:_identifier(value['run_id'])
    if template is not None:
        if not _hex(template.get('manifest_sha256')):raise ValueError('Original template manifest SHA required')
        target=template.get('target_run_id');_identifier(target)
        if value['run_id']is not None and value['run_id']!=target:raise ValueError('Run ID differs from approved template')
        value['run_id']=target
    value['launch_template_sha256']=None if template is None else _hash(template)
    return value,template,base


def _inventory(root):
    result={}
    for name in sorted(selected_files(root)):
        if _code_or_config(name):
            path=contained(root,name);before=path.stat();h=digest(path);after=path.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError('Code changed while fingerprinting: '+name)
            result[name]={'sha256':h,'bytes':before.st_size}
    return result


def _fingerprint(request,sources,archive):
    return _hash({'version':VERSION,'request':request,'sources':sources,'base_archive':archive})


def _snapshot_request(value):
    keys=set(_default_request())-{'launch_template'}|{'launch_template_sha256'}
    if (not isinstance(value,dict)or set(value)!=keys or value['version']!=REQUEST_VERSION
            or value['stage']not in STAGES or not isinstance(value['base_manifest'],str)
            or not value['base_manifest']or not _hex(value['base_manifest_sha256'])
            or not _hex(value['reuse_archive_bundle_id'],24)
            or any(not isinstance(value[k],str)or not value[k]for k in ('profile','workspace','environment'))):
        raise ValueError('Invalid normalized preparation request')
    if value['run_id']is not None:_identifier(value['run_id'])
    template=value['launch_template_sha256']
    if ((value['stage']=='rehearsal'and template is not None)
            or (value['stage']!='rehearsal'and not _hex(template))):
        raise ValueError('Provider template authorization differs')


def _target(request):
    from .fresh_case import FUNCTION_IDS
    return {'profile':request['profile'],'workspace':request['workspace'],
        'environment':request['environment'],'function_ids':dict(FUNCTION_IDS)}


def _validate_launch(stage,launch,manifest_sha,run_id):
    if stage=='rehearsal':return None
    if stage=='query-replay-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.query_replay_retry_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/query_replay_retry_service.py'
    elif stage=='query-replay':
        from pipeline_v2.deployments.modal_cm4_runtime.query_replay_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/query_replay_service.py'
    elif stage=='catalog-recovery':
        from pipeline_v2.deployments.modal_cm4_runtime.catalog_recovery_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/catalog_recovery_service.py'
    elif stage in ('attribution-query-compare','attribution-query-supplement'):
        from pipeline_v2.deployments.modal_cm4_runtime.query_compare_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/query_compare_service.py'
    elif stage=='retrieval-compare-pin-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_pin_retry_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/matched_pin_retry_service.py'
    elif stage=='retrieval-compare-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_retry_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/matched_retry_service.py'
    elif stage=='retrieval-compare':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/matched_service.py'
    elif stage=='fresh-case':
        from pipeline_v2.deployments.modal_cm4_runtime.fresh_case_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/fresh_case_service.py'
    elif stage=='paid-run-adopt':
        from pipeline_v2.deployments.modal_cm4_runtime.paid_adoption_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/paid_adoption_service.py'
    elif stage=='live-checkpoint-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.live_checkpoint_retry_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/live_checkpoint_retry_service.py'
    elif stage=='live-checkpoint':
        from pipeline_v2.deployments.modal_cm4_runtime.live_checkpoint_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/live_checkpoint_service.py'
    else:
        from pipeline_v2.deployments.modal_cm4_runtime.survey_b_resume_service import validate_config
        path='pipeline_v2/deployments/modal_cm4_runtime/survey_b_resume_service.py'
    validate_config(launch,manifest_sha,run_id)
    return path


def _launch(request,template,manifest_sha):
    run_id=request['run_id']or('cpu-prepared-'+manifest_sha[:20]+'-'+_hash(request)[:8])
    _identifier(run_id)
    if template is None:return run_id,None
    launch=deepcopy(template);launch['manifest_sha256']=manifest_sha
    return run_id,launch


def _commands(package,*,legacy_deploy=False):
    prefix=['.venv/Scripts/python.exe','-m','pipeline_v2.experiments.cm4_modal_runtime.handoff']
    return {'inspect':prefix+['inspect','--package',str(package)],
        'preflight':prefix+['preflight','--package',str(package)],
        'upload':prefix+['upload','--package',str(package)],
        'submit':prefix+['submit','--package',str(package)],
        'collect':prefix+['collect','--package',str(package)],
        'deploy_cpu':(['.venv/Scripts/modal.exe','deploy','pipeline_v2/deployments/modal_cm4_runtime/app.py']
            if legacy_deploy else ['.venv/Scripts/modal.exe','deploy','-m',
                'pipeline_v2.deployments.modal_cm4_runtime.app'])}


def _plan(package,request,metadata,manifest,launch,*,legacy_deploy=False):
    mh=digest(package/'bundle/manifest.json');run_id,_=_launch(request,None,mh)
    if launch is not None:run_id=launch['target_run_id']
    config=None if launch is None else('cm4-handoff-'+mh[:12]+'-'+_hash(request)[:12]+'.json')
    upload=[]
    for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json'):
        path=package/'bundle'/name
        upload.append({'local_path':str(path),'remote_path':'bundles/'+mh[:24]+'/'+name,
            'sha256':digest(path),'bytes':path.stat().st_size})
    if launch is not None:
        path=package/'launch.json'
        upload.append({'local_path':str(path),'remote_path':'specs/'+config,
            'sha256':digest(path),'bytes':path.stat().st_size})
    caps={'controller':0,'embedding':0,'reranker':0}if launch is None else{
        'controller':launch['max_new_controller_calls'],
        'embedding':manifest['remaining_budgets']['embedding']['max_requests'],
        'reranker':manifest['remaining_budgets']['reranker']['max_requests']}
    if request['stage']in('fresh-case','retrieval-compare','retrieval-compare-retry','retrieval-compare-pin-retry','attribution-query-compare','attribution-query-supplement') and launch and launch.get('runtime_profile',{}).get('helper_allowance'):
        # Display sealed launch authorization, never current defaults. Old
        # package collection must survive a future profile allowance change.
        effective=deepcopy(launch['runtime_profile']['helper_allowance'])
        if request['stage']=='retrieval-compare-pin-retry':
            effective['embedding']['max_requests']-=1
            effective['embedding']['max_input_tokens']-=51
        caps.update(embedding=effective['embedding']['max_requests'],reranker=effective['reranker']['max_requests'])
    if request['stage']in('live-checkpoint','live-checkpoint-retry'):
        caps.update(launch['source_contract']['remaining_helper_requests'])
    if request['stage']=='paid-run-adopt':caps.update(embedding=5,reranker=6)
    if request['stage']=='catalog-recovery':
        caps.update(launch['source_contract']['remaining'])
    if request['stage']in('query-replay','query-replay-retry'):
        caps.update(controller=launch['max_new_controller_calls']+launch['query_generation_calls'],
            embedding=launch['runtime_profile']['helper_allowance']['embedding']['max_requests'],
            reranker=launch['runtime_profile']['helper_allowance']['reranker']['max_requests'])
    return {**({'effective_helper_allowance':effective if request['stage']=='retrieval-compare-pin-retry' else deepcopy(launch['runtime_profile']['helper_allowance'])} if launch and launch.get('runtime_profile',{}).get('helper_allowance') else {}),
        **({'runtime_profile':deepcopy(launch['runtime_profile'])} if launch and 'runtime_profile' in launch else {}),
        'version':PLAN_VERSION,'package':str(package),'bundle_id':mh[:24],
        'manifest_sha256':mh,'stage':request['stage'],'target_run_id':run_id,
        'config_relative':config,'config_sha256':None if launch is None else digest(package/'launch.json'),
        'profile':request['profile'],'workspace':request['workspace'],'environment':request['environment'],
        'execution_target':metadata['execution_target'],'request_sha256':_hash(request),
        'source_fingerprint':metadata['source_fingerprint'],'upload_items':upload,
        'upload_bytes':sum(row['bytes']for row in upload),'archive_upload_bytes':0,
        'model_calls_authorized':sum(caps.values()),'provider_request_caps':caps,
        'max_new_controller_calls':0 if launch is None else launch['max_new_controller_calls'],
        'allowance_reset':False,'commands':_commands(package,legacy_deploy=legacy_deploy),
        'data_verification':'Inherited base hashes; cloud extraction verifies full contents'}


def _manifest_check(package,request,metadata):
    manifest=read_json(package/'bundle/manifest.json');base_path=package/'bundle/base-manifest.json'
    if digest(base_path)!=request['base_manifest_sha256']:raise ValueError('Historical base manifest changed')
    base=read_json(base_path);layer=manifest.get('layer',{})
    sources=metadata['source_files']
    expected_files=deepcopy(base['files'])
    if set(base['files'])-set(manifest['files']):raise ValueError('Base files deleted')
    for name,record in sources.items():
        safe_relative(name)
        if not _code_or_config(name):raise ValueError('Unexpected fingerprint source')
        if (set(record)!={'sha256','bytes'}or not _hex(record['sha256'])
                or type(record['bytes'])is not int or record['bytes']<0):raise ValueError('Invalid source descriptor')
        from .bundle import overlay_source_allowed, runtime_profile_file
        if name not in base['files']and not overlay_source_allowed(name, configuration=layer.get('version')=='cm4-modal-config-overlay-v2'):
            raise ValueError('Unexpected new non-code file')
        if name.startswith('pipeline_v2/configs/')and record!=base['files'].get(name) and not(layer.get('version')=='cm4-modal-config-overlay-v2' and runtime_profile_file(name)):
            raise ValueError('Pinned configuration changed')
        expected_files[name]=record
    if manifest['files']!=expected_files:raise ValueError('Overlay file inventory changed')
    compatibility=layer.get('historical_compatibility_files',[])
    if (not isinstance(compatibility,list) or compatibility!=sorted(set(compatibility))
            or any(n not in base['files'] or n in sources for n in compatibility)):
        raise ValueError('Invalid historical compatibility inventory')
    if {n:r for n,r in manifest['files'].items()if _code_or_config(n) and n not in compatibility}!=sources:
        raise ValueError('Source inventory is incomplete')
    changed=sorted(n for n,r in sources.items()if r!=base['files'].get(n))
    overlay=package/'bundle/overlay.tar'
    expected=deepcopy(base)
    expected.update(files=expected_files,file_count=len(expected_files),
        total_bytes=sum(r['bytes']for r in expected_files.values()),
        code={n:r['sha256']for n,r in expected_files.items()if n.startswith('pipeline_v2/')
            and n.endswith('.py')and '/reviews/'not in n and '/artifacts/'not in n})
    expected['layer']={'version':('cm4-modal-config-overlay-v2' if any(runtime_profile_file(n) for n in changed) else 'cm4-modal-code-overlay-v1'),'base_manifest':'base-manifest.json',
        'base_manifest_sha256':request['base_manifest_sha256'],'overlay_archive':'overlay.tar',
        'overlay_files':changed,'data_verification':'Inherited base hashes; size-only local checks; full cloud verification required',
        'overlay_sha256':digest(overlay),'overlay_bytes':overlay.stat().st_size,
        'base_archive_bytes':metadata['base_archive']['bytes']}
    if 'historical_compatibility_files' in layer:
        expected['layer']['historical_compatibility_files']=compatibility
    if manifest!=expected:raise ValueError('Manifest differs from closed overlay derivation')
    with tarfile.open(overlay,'r:')as tar:
        members=tar.getmembers()
        if [member.name for member in members]!=changed or any(not m.isfile()for m in members):
            raise ValueError('Overlay members changed')
        for member in members:
            stream=tar.extractfile(member)
            raw=stream.read()if stream is not None else b''
            if len(raw)!=sources[member.name]['bytes']or sha256(raw).hexdigest()!=sources[member.name]['sha256']:
                raise ValueError('Overlay source bytes changed')
    if read_json(package/'bundle/archive-reference.json')!=reference(manifest,request['reuse_archive_bundle_id']):
        raise ValueError('Archive reference changed')
    origin=read_json(package/'bundle/archive-source.json')
    if (origin.get('base_manifest_sha256')!=request['base_manifest_sha256']
            or origin.get('bytes')!=metadata['base_archive']['bytes']
            or origin.get('mtime_ns')!=metadata['base_archive']['mtime_ns']
            or origin.get('copy_created')is not False):raise ValueError('Local base archive provenance changed')
    return manifest


def _artifact_names(template):
    return set(ARTIFACTS)|({'template.json','launch.json'}if template is not None else set())


def inspect_package(package,root=None,require_worktree=False):
    original=Path(package)
    if original.is_symlink():raise ValueError('Package symlink forbidden')
    package=original.resolve()
    committed=_file(package,'complete.json')
    if not committed.is_file():raise ValueError('Package is incomplete or preparation is still running; preserve it')
    complete=read_json(committed)
    if set(complete)!={'version','source_fingerprint','request_sha256','artifacts'}or complete['version']!=VERSION:
        raise ValueError('Uncommitted or foreign package')
    request=read_json(_file(package,'request.json'));metadata=read_json(_file(package,'metadata.json'))
    _snapshot_request(request)
    if (metadata.get('version')!=VERSION or request.get('version')!=REQUEST_VERSION
            or request.get('stage')not in STAGES):raise ValueError('Package version/stage changed')
    template=None if request.get('launch_template_sha256')is None else read_json(_file(package,'template.json'))
    if (template is not None and _hash(template)!=request['launch_template_sha256']
            or template is None and request['stage']!='rehearsal'):
        raise ValueError('Approved launch template changed')
    names=_artifact_names(template)
    if set(complete['artifacts'])!=names:raise ValueError('Closed package artifact inventory changed')
    for name in names:
        path=_file(package,name);row=complete['artifacts'][name]
        if row!={'sha256':digest(path),'bytes':path.stat().st_size}:raise ValueError('Prepared artifact changed: '+name)
    actual=set()
    for path in package.rglob('*'):
        relative=path.relative_to(package).as_posix()
        if relative.split('/')[0]=='execution':
            if path.is_symlink():raise ValueError('Operational receipt symlink forbidden')
            continue
        if path.is_symlink():raise ValueError('Prepared package symlink forbidden')
        if path.is_file():actual.add(relative)
    if actual!=names|{'complete.json'}:raise ValueError('Unexpected files in immutable package')
    fp=_fingerprint(request,metadata['source_files'],metadata['base_archive'])
    if (metadata['source_fingerprint']!=fp or complete['source_fingerprint']!=fp
            or complete['request_sha256']!=_hash(request)
            or package.name!=fp[:24]+'-'+_hash(request)[:12]):raise ValueError('Package identity changed')
    target=metadata['execution_target']
    if (not isinstance(target,dict)or set(target)!={'profile','workspace','environment','function_ids'}
            or any(target[k]!=request[k]for k in ('profile','workspace','environment'))
            or set(target['function_ids'])!={'controller','embedding','reranker','cpu'}
            or any(not isinstance(v,str)or not v.startswith('fu-')for v in target['function_ids'].values())):
        raise ValueError('Execution target binding changed')
    manifest=_manifest_check(package,request,metadata);mh=digest(package/'bundle/manifest.json')
    run,launch=_launch(request,template,mh)
    if launch is not None and read_json(package/'launch.json')!=launch:raise ValueError('Launch differs from approved template')
    proof=metadata['launch_validation']
    validator=proof.get('validator_path')
    if (proof.get('stage')!=request['stage']or proof.get('target_run_id')!=run
            or proof.get('manifest_sha256')!=mh
            or (validator is not None and proof.get('validator_sha256')!=manifest['code'].get(validator))):
        raise ValueError('Prepare-time launch validation proof changed')
    plan=read_json(package/'plan.json')
    expected=_plan(package,request,metadata,manifest,launch)
    if plan!=expected:
        # Collect must remain available for an already admitted sealed package.
        # Accept only the exact historical argv, never arbitrary commands or a
        # legacy launch/upload after this deploy bug was fixed. All artifact,
        # plan/caps/call checks still apply; no old package is rewritten.
        if require_worktree or plan!=_plan(package,request,metadata,manifest,launch,legacy_deploy=True):
            raise ValueError('Prepared plan differs from closed derivation')
    if (package/'plan.sha256').read_text(encoding='ascii').strip()!=digest(package/'plan.json'):
        raise ValueError('Plan seal differs')
    if read_json(package/'commands.json')!=plan['commands']:raise ValueError('AG commands changed')
    if require_worktree:
        root=Path(root or metadata['source_root']).resolve()
        if (request['profile'],request['workspace'],request['environment'])!=('vanmmm400','vanmmm400','main'):
            raise ValueError('Current pinned execution scope changed')
        if _inventory(root)!=metadata['source_files']:raise ValueError('Working code/config changed; prepare a new package')
        base=_path(root,request['base_manifest']);archive=base.parent/'bundle.tar'
        if digest(base)!=request['base_manifest_sha256']or archive.is_symlink()or not archive.is_file():
            raise ValueError('Immutable local base changed')
        stat=archive.stat()
        if {'bytes':stat.st_size,'mtime_ns':stat.st_mtime_ns}!=metadata['base_archive']:
            raise ValueError('Immutable local base archive identity changed')
        if _target(request)!=target:raise ValueError('Current execution target changed')
        _validate_launch(request['stage'],launch,mh,run)
    return plan


def prepare(root,request_path=None,output_root=None):
    root=Path(root).resolve();request,template,base=_request(root,request_path)
    source=_inventory(root);archive=base.parent/'bundle.tar'
    if archive.is_symlink()or not archive.is_file():raise ValueError('Immutable local base archive missing')
    stat=archive.stat();archive_identity={'bytes':stat.st_size,'mtime_ns':stat.st_mtime_ns}
    fp=_fingerprint(request,source,archive_identity)
    output=Path(output_root)if output_root is not None else root/'cache/cm4-prepared'
    if not output.is_absolute():output=root/output
    if output.is_symlink():raise ValueError('Preparation output symlink forbidden')
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    package=output/(fp[:24]+'-'+_hash(request)[:12])
    try:package.mkdir()  # atomic per-request/code claim; partial failures are retained
    except FileExistsError:
        plan=inspect_package(package,root=root,require_worktree=True)
        return {'package':str(package),'plan':plan,'reused':True,'provider_calls':0}
    write_once(package/'request.json',request)
    if template is not None:write_once(package/'template.json',template)
    prepare_update(root,base,package/'bundle',expected_base_sha256=request['base_manifest_sha256'])
    manifest=read_json(package/'bundle/manifest.json');mh=digest(package/'bundle/manifest.json')
    compatibility=manifest.get('layer',{}).get('historical_compatibility_files',[])
    if {n:r for n,r in manifest['files'].items()if _code_or_config(n) and n not in compatibility}!=source:
        raise ValueError('Sources changed during preparation; preserve partial package')
    write_once(package/'bundle/archive-reference.json',reference(manifest,request['reuse_archive_bundle_id']))
    run_id,launch=_launch(request,template,mh)
    validator=_validate_launch(request['stage'],launch,mh,run_id)
    if launch is not None:
        from .fresh_case import execution_target
        execution_target(root)
        write_once(package/'launch.json',launch)
    validation={'stage':request['stage'],'target_run_id':run_id,'manifest_sha256':mh,
        'validator_path':validator,'validator_sha256':None if validator is None else source[validator]['sha256']}
    metadata={'version':VERSION,'source_root':str(root),'source_files':source,'source_fingerprint':fp,
        'base_archive':archive_identity,'execution_target':_target(request),'launch_validation':validation,
        'data_verification':'Inherited hashes, not a fresh corpus content audit'}
    write_once(package/'metadata.json',metadata)
    plan=_plan(package,request,metadata,manifest,launch);write_once(package/'plan.json',plan)
    with (package/'plan.sha256').open('x',encoding='ascii')as stream:
        stream.write(digest(package/'plan.json')+'\n')
    write_once(package/'commands.json',plan['commands'])
    names=_artifact_names(template)
    complete={'version':VERSION,'source_fingerprint':fp,'request_sha256':_hash(request),
        'artifacts':{name:{'sha256':digest(package/name),'bytes':(package/name).stat().st_size}for name in sorted(names)}}
    write_once(package/'complete.pending.json',complete)
    if (package/'complete.json').exists():raise ValueError('Package commit already exists')
    (package/'complete.pending.json').replace(package/'complete.json')
    plan=inspect_package(package,root=root,require_worktree=True)
    return {'package':str(package),'plan':plan,'reused':False,'provider_calls':0}
