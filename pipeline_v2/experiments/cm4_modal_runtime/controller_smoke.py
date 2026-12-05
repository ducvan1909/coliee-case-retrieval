"""Finite G1 protocol smoke, run explicitly by AG; imports perform no RPC.

The owner fence and per-effect admissions are never cleared. A lost spawn ID is
unknown, not permission to submit again. Collection always uses the saved call.
"""
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from time import perf_counter
import uuid

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import HarnessError,TransportError,fingerprint
from pipeline_v2.configuration import validate_snapshot
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once

VERSION='cm4-controller-g1-smoke-v1'
PROFILE='ducvan122006'
FENCE_PREFIX='g1-controller-smoke:'
_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}')


def require(ok,message):
    if not ok:raise HarnessError('Controller G1 smoke: '+message)


def _finite(value):return type(value)in(int,float)and math.isfinite(value)and value>=0


def _schema_local(value):
    if isinstance(value,dict):
        for key,child in value.items():
            if key in('$ref','$dynamicRef'):
                require(isinstance(child,str)and child.startswith('#/'),'external schema references forbidden')
            _schema_local(child)
    elif isinstance(value,list):
        for child in value:_schema_local(child)


def validate_plan(plan,root=None):
    fields={'version','run_id','profile','configuration','controller_source_sha256',
        'expected_xgrammar_version','max_generation_calls','max_runtime_calls',
        'allow_provider_execution','probes'}
    require(isinstance(plan,dict)and set(plan)==fields and plan['version']==VERSION,'closed versioned plan required')
    require(isinstance(plan['run_id'],str)and _ID.fullmatch(plan['run_id']),'safe finite run identifier required')
    require(plan['profile']==PROFILE and plan['allow_provider_execution']is True,'explicit G1 account/execution authorization required')
    snapshot=validate_snapshot(plan['configuration']);target=snapshot['target'];model=snapshot['models']['controller']
    require(target['workspace']==PROFILE and target['environment']=='main'
        and all(target['function_ids'].values()),'fully bound target on requested account required')
    require(model['model']=='Qwen/Qwen3.8-27B-FP8','this G1 plan requires Qwen3.8 controller')
    require(isinstance(plan['controller_source_sha256'],str)
        and re.fullmatch('[a-f0-9]{64}',plan['controller_source_sha256']),'exact controller source pin required')
    require(isinstance(plan['expected_xgrammar_version'],str)and bool(plan['expected_xgrammar_version'].strip()),'exact decoder version required')
    probes=plan['probes']
    require(isinstance(probes,list)and 1<=len(probes)<=32,'one to32 finite probes required')
    require(type(plan['max_generation_calls'])is int and plan['max_generation_calls']==len(probes)
        and type(plan['max_runtime_calls'])is int and plan['max_runtime_calls']==1,'exact bounded call caps required')
    seen=set();transport=None
    if root is not None:
        from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
        root=Path(root)
        source=root/'pipeline_v2/deployments/configured_controller/app.py'
        require(sha256(source.read_bytes()).hexdigest()==plan['controller_source_sha256'],'local controller source changed')
        transport=ProfiledQwenTransport(root/model['tokenizer_dir'],model_profile=model,
            resources=snapshot['resources'],remote_factory=lambda:None,wait_seconds=None)
    for probe in probes:
        require(isinstance(probe,dict)and set(probe)=={'id','rendered_prompt','schema',
            'expected_input_tokens','max_output_tokens','semantic_claim'},'closed probe packet required')
        ident=probe['id'];require(isinstance(ident,str)and _ID.fullmatch(ident)
            and ident!='runtime'and ident not in seen,'unique safe probe identifiers required');seen.add(ident)
        require(probe['semantic_claim']is False,'G1 cannot assert legal quality')
        require(isinstance(probe['rendered_prompt'],str)and bool(probe['rendered_prompt'].strip()),'nonempty frozen prompt required')
        require(type(probe['expected_input_tokens'])is int and 0<probe['expected_input_tokens']<=snapshot['policy']['max_input_tokens']
            and type(probe['max_output_tokens'])is int and 0<probe['max_output_tokens']<=snapshot['policy']['max_output_tokens']
            and probe['expected_input_tokens']+probe['max_output_tokens']<=model['context_tokens'],'probe exceeds admitted token caps')
        require(isinstance(probe['schema'],dict)and bool(probe['schema']),'nonempty schema required')
        _schema_local(probe['schema']);Draft202012Validator.check_schema(probe['schema'])
        if transport is not None:
            require(transport._count_prompt(probe['rendered_prompt'])==probe['expected_input_tokens'],'frozen prompt/token count differs')
    return deepcopy(plan)


def validate_runtime(plan,value):
    require(isinstance(value,dict),'runtime attestation object required')
    model=plan['configuration']['models']['controller']
    expected={'model':model['model'],'revision':model['revision'],'image':model['image'],
        'vllm_version':model['vllm_version'],'xgrammar_version':plan['expected_xgrammar_version'],
        'tokenizer_assets':model['assets'],'context_tokens':model['context_tokens'],
        'output_tokens':plan['configuration']['policy']['max_output_tokens'],
        'temperature':0.0,'enable_thinking':False,'max_num_seqs':1,
        'deployment_source_sha256':plan['controller_source_sha256'],
        'structured_outputs':model['structured_outputs']}
    require(all(value.get(key)==expected_value for key,expected_value in expected.items()),'runtime/model/tokenizer/decoder/source contract differs')
    require(value.get('enable_thinking')is False and type(value.get('max_num_seqs'))is int,
        'runtime sampling types differ')
    gpu=value.get('gpu');require(isinstance(gpu,str)and gpu.upper()in(model['gpu'].upper(),'NVIDIA '+model['gpu'].upper()),'runtime GPU differs')
    require(_finite(value.get('startup_seconds')),'invalid runtime startup duration')
    memory=value.get('vram');keys={'free_bytes','total_bytes','allocated_bytes','reserved_bytes','peak_allocated_bytes','peak_reserved_bytes'}
    require(isinstance(memory,dict)and set(memory)==keys
        and all(type(memory[key])is int and memory[key]>=0 for key in keys)
        and memory['total_bytes']>0 and memory['free_bytes']<=memory['total_bytes']
        and memory['allocated_bytes']<=memory['reserved_bytes']<=memory['total_bytes']
        and memory['peak_allocated_bytes']<=memory['peak_reserved_bytes']<=memory['total_bytes'],
        'invalid VRAM observation')
    return deepcopy(value)


def validate_generation(plan,probe,raw):
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    model=plan['configuration']['models']['controller']
    ModalQwenTransport._model_reply(raw,probe['expected_input_tokens'],probe['max_output_tokens'],{},model_profile=model)
    policy={'config':model['structured_outputs'],'xgrammar_version':plan['expected_xgrammar_version'],
        'deployment_source_sha256':plan['controller_source_sha256']}
    require(raw.get('structured_outputs_policy')==policy,'generation decoder/source policy differs')
    validate_runtime(plan,raw.get('runtime_evidence'))
    def pairs(items):
        value={}
        for key,child in items:
            require(key not in value,'duplicate JSON output key');value[key]=child
        return value
    try:
        parsed=json.loads(raw['text'],object_pairs_hook=pairs,
            parse_constant=lambda _:(_ for _ in ()).throw(HarnessError('Nonfinite model JSON')))
    except(ValueError,TypeError)as exc:raise HarnessError('Controller G1 smoke: complete JSON output required')from exc
    Draft202012Validator(probe['schema']).validate(parsed)
    return parsed


def _safe_directory(path):
    path=Path(path)
    require(not any(p.is_symlink()for p in(path,*path.parents)),'journal symlink forbidden')
    path.mkdir(parents=True,exist_ok=True)
    return path


def _default_owners(plan):
    import modal
    from modal.config import _profile
    target=plan['configuration']['target']
    require(_profile==plan['profile'],'select the admitted SDK profile before importing Modal')
    require(modal.Workspace.from_context().hydrate().name==target['workspace'],'actual workspace differs')
    # This explicit AG operation may initialize a missing store; it never clears one.
    return modal.Dict.from_name(target['storage']['owners'],environment_name=target['environment'],create_if_missing=True).hydrate()


def _default_methods(plan):
    import modal
    from .configured import lookup,target_of
    target=target_of(plan['configuration']);generate,instance=lookup(modal,target,'controller',return_instance=True)
    inspect=instance.inspect_runtime.hydrate()
    require(inspect.object_id==target['function_ids']['controller'],'runtime inspection method pin differs')
    return {'generate':generate,'inspect_runtime':inspect}


def _resolve(ident):
    import modal
    return modal.FunctionCall.from_id(ident)


def _wait(plan,call,telemetry):
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    resources=plan['configuration']['resources']
    return ModalQwenTransport._wait_for_result(call,telemetry,component='controller_g1_smoke',
        poll_seconds=resources['result_poll_seconds'],reconnect_seconds=resources['result_reconnect_seconds'])


def _claim(plan,directory,owners):
    admission=directory/'admission.json';existed=admission.exists();key=FENCE_PREFIX+plan['run_id'];existing=owners.get(key)
    require(existing is None or existed,'remote G1 grant exists without local admission; never recreate/resubmit')
    if existed:
        value=read_json(admission)
        require(set(value)=={'version','run_id','plan_sha256','nonce'}and value['version']==VERSION
            and value['run_id']==plan['run_id']and value['plan_sha256']==fingerprint(plan),'local G1 admission changed')
    else:
        require(not any(directory.iterdir()),'foreign journal exists without G1 admission')
        require(owners.get('global-cpu-owner')is None,'CPU owner active; do not overlap new G1 smoke')
        value={'version':VERSION,'run_id':plan['run_id'],'plan_sha256':fingerprint(plan),'nonce':uuid.uuid4().hex}
        write_once(admission,value)
    grant={**value,'max_generation_calls':plan['max_generation_calls'],'max_runtime_calls':1,
        'configuration_sha256':fingerprint(plan['configuration']),'allowance_reset':False}
    if existing is not None:require(existing==grant,'G1 remote grant changed')
    else:
        require(not(directory/'effects').exists(),'remote grant missing after effects started; never recreate/reset')
        require(owners.put(key,grant,skip_if_exists=True)or owners.get(key)==grant,'G1 admission raced; preserve journal')
    return grant


def _error_record(directory,exc):
    index=len(list(directory.glob('collection-error-*.json')))+1
    write_once(directory/f'collection-error-{index:04d}.json',{'error_type':type(exc).__name__,
        'transport_code':str(exc)if isinstance(exc,TransportError)else None,'resend_authorized':False})


def _unique_call(directory,folder,call_id):
    for path in(directory/'effects').glob('*/submission.json'):
        if path.parent!=folder:
            require(read_json(path).get('call_id')!=call_id,'provider call reused across smoke effects')


def _effect_fence(plan,request):
    return {'version':VERSION,'run_id':plan['run_id'],'plan_sha256':request['plan_sha256'],
        'request_id':request['request_id'],'effect_id':request['effect_id'],'kind':request['kind'],
        'function_id':request['function_id'],'claim_nonce':request['claim_nonce'],
        'allowance_reset':False}


def _effect(plan,directory,ident,kind,args,validate,methods,resolve,wait,owners):
    folder=_safe_directory(directory/'effects'/ident);request={'plan_sha256':fingerprint(plan),
        'request_id':fingerprint([VERSION,fingerprint(plan),ident,kind,args]),'effect_id':ident,
        'kind':kind,'args':deepcopy(args),'function_id':plan['configuration']['target']['function_ids']['controller']}
    admission=folder/'admission.json';submission=folder/'submission.json';rawpath=folder/'raw.json';receiptpath=folder/'receipt.json'
    key=FENCE_PREFIX+plan['run_id']+':effect:'+ident
    if admission.exists():
        previous=read_json(admission)
        require(set(previous)==set(request)|{'claim_nonce'}
            and all(previous.get(k)==v for k,v in request.items())
            and isinstance(previous.get('claim_nonce'),str)
            and re.fullmatch('[a-f0-9]{32}',previous['claim_nonce']), 'effect admission changed')
        request=previous
        require(owners.get(key)==_effect_fence(plan,request),'saved effect remote fence differs or is missing')
        # Even a matching fence/nonce cannot prove which copied journal writer
        # won the original atomic put. Only a saved call ID permits collection.
        require(submission.exists(),'unknown admitted spawn without saved call ID; never resend')
    else:
        require(not any(folder.iterdir()),'effect artifacts exist without admission')
        method=methods()[kind]
        require(getattr(method,'object_id',None)==request['function_id'],'controller method target differs')
        request['claim_nonce']=uuid.uuid4().hex
        write_once(admission,request)
        try:
            # A run-level grant alone does not stop two copies of its local
            # journal from spawning the same effect. Only this invocation's
            # successful atomic insertion authorizes the following spawn.
            require(owners.put(key,_effect_fence(plan,request),skip_if_exists=True)is True,
                'effect already remotely admitted or claim uncertain; never resend')
            call=method.spawn(*args)
            call_id=getattr(call,'object_id',None)
            require(isinstance(call_id,str)and call_id.startswith('fc-'),'spawn did not return a durable call ID')
            _unique_call(directory,folder,call_id)
            write_once(submission,{'request_id':request['request_id'],'call_id':call_id})
        except BaseException as exc:
            _error_record(folder,exc);raise
    require(submission.exists(),'unknown admitted spawn without saved call ID; never resend')
    saved=read_json(submission)
    require(set(saved)=={'request_id','call_id'}and saved['request_id']==request['request_id']
        and isinstance(saved['call_id'],str)and saved['call_id'].startswith('fc-'),'saved call binding differs')
    _unique_call(directory,folder,saved['call_id'])
    if receiptpath.exists():
        receipt=read_json(receiptpath)
        require(receipt.get('request_id')==request['request_id']and receipt.get('call_id')==saved['call_id'],
            'receipt call binding differs')
        require(receipt['status']=='success','prior invalid/failed G1 effect; no automatic retry')
        require(rawpath.exists()and fingerprint(read_json(rawpath))==receipt['raw_sha256'],'saved raw/receipt changed')
        validate(read_json(rawpath));return read_json(rawpath)
    telemetry={'request_id':request['request_id'],'call_id':saved['call_id']};started=perf_counter()
    if rawpath.exists():raw=read_json(rawpath)
    else:
        try:
            raw=wait(resolve(saved['call_id']),telemetry)
            write_once(rawpath,raw)
        except BaseException as exc:
            _error_record(folder,exc)
            if isinstance(exc,TransportError)and not exc.unknown:
                write_once(receiptpath,{'request_id':request['request_id'],'call_id':saved['call_id'],
                    'status':'failed','raw_sha256':None,'telemetry':telemetry,'error_type':type(exc).__name__,
                    'unknown_usage':True,'semantic_claim':False})
            raise
    try:validate(raw)
    except Exception as exc:
        write_once(receiptpath,{'request_id':request['request_id'],'call_id':saved['call_id'],
            'status':'invalid','raw_sha256':fingerprint(raw),'telemetry':telemetry,
            'elapsed_seconds':perf_counter()-started,'error_type':type(exc).__name__,'semantic_claim':False})
        raise
    write_once(receiptpath,{'request_id':request['request_id'],'call_id':saved['call_id'],
        'status':'success','raw_sha256':fingerprint(raw),'telemetry':telemetry,
        'elapsed_seconds':perf_counter()-started,'semantic_claim':False})
    return raw


def summarize(plan,outdir):
    directory=Path(outdir);rows=[]
    for ident,kind in [('runtime','inspect_runtime')]+[(p['id'],'generate')for p in plan['probes']]:
        folder=directory/'effects'/ident
        admitted=(folder/'admission.json').is_file();submitted=(folder/'submission.json').is_file()
        raw=read_json(folder/'raw.json')if(folder/'raw.json').is_file()else{}
        receipt=read_json(folder/'receipt.json')if(folder/'receipt.json').is_file()else{}
        rows.append({'id':ident,'kind':kind,'admitted':admitted,'submitted':submitted,
            'status':receipt.get('status','unknown'if admitted else'not_started'),
            'input_tokens':raw.get('input_tokens')if type(raw.get('input_tokens'))is int and raw['input_tokens']>=0 else None,
            'output_tokens':raw.get('output_tokens')if type(raw.get('output_tokens'))is int and raw['output_tokens']>=0 else None,
            'provider_seconds':raw.get('latency_seconds')if _finite(raw.get('latency_seconds'))else None})
    generation=[r for r in rows if r['kind']=='generate'];unknown=any(r['status']=='unknown'for r in rows)
    success=all(r['status']=='success'for r in rows)
    status='PASS_G1_PROTOCOL'if success else'UNKNOWN'if unknown else'FAILED'if any(r['status']in('invalid','failed')for r in rows)else'INCOMPLETE'
    return {'version':VERSION,'run_id':plan['run_id'],'plan_sha256':fingerprint(plan),'status':status,
        'max_generation_calls':plan['max_generation_calls'],'max_runtime_calls':1,
        'generation_admissions':sum(r['admitted']for r in generation),'runtime_admissions':int(rows[0]['admitted']),
        'generation_success':sum(r['status']=='success'for r in generation),
        'invalid_calls':sum(r['status']=='invalid'for r in rows),'failed_calls':sum(r['status']=='failed'for r in rows),
        'unknown_calls':sum(r['status']=='unknown'for r in rows),
        'known_input_tokens':sum(r['input_tokens']or 0 for r in generation),
        'known_output_tokens':sum(r['output_tokens']or 0 for r in generation),
        'known_provider_seconds':sum(r['provider_seconds']or 0 for r in generation),
        'unknown_input_calls':sum(r['admitted']and r['input_tokens']is None for r in generation),
        'unknown_output_calls':sum(r['admitted']and r['output_tokens']is None for r in generation),
        'gpu_billed_seconds':None,'allocated_idle_seconds':None,'money_cost':None,
        'model_quality_claim':False,'experiment_ready':False,'resend_authorized':False,'rows':rows}


def run(plan,outdir,*,owners=None,method_factory=None,resolve=None,wait=None,root=None):
    plan=validate_plan(plan,root);directory=_safe_directory(outdir)
    owners=_default_owners(plan)if owners is None else owners
    _claim(plan,directory,owners)
    cached={}
    def methods():
        if not cached:
            value=(method_factory or _default_methods)(plan)
            require(isinstance(value,dict)and set(value)=={'generate','inspect_runtime'},'both pinned controller methods required')
            cached.update(value)
        return cached
    resolve=resolve or _resolve
    wait=wait or(lambda call,telemetry:_wait(plan,call,telemetry))
    error=None
    try:
        _effect(plan,directory,'runtime','inspect_runtime',[],lambda value:validate_runtime(plan,value),methods,resolve,wait,owners)
        for probe in plan['probes']:
            _effect(plan,directory,probe['id'],'generate',
                [probe['rendered_prompt'],probe['schema'],probe['max_output_tokens']],
                lambda raw,p=probe:validate_generation(plan,p,raw),methods,resolve,wait,owners)
    except BaseException as exc:error=exc
    result=summarize(plan,directory)
    index=len(list(directory.glob('summary-*.json')))+1
    write_once(directory/f'summary-{index:04d}.json',result)
    if error is not None:raise error
    return result
