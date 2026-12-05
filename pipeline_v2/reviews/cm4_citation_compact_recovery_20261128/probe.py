"""One compact-JSON-policy canary of frozen turn 68. No pipeline/action execution."""
import argparse
import importlib.util
from contextlib import contextmanager
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[3]
SCRIPT=Path(__file__).resolve()
FAILED=ROOT/'pipeline_v2/reviews/cm4_citation_p3_actual_20261128/failed_request.json'
OLD=ROOT/'cache/p3c3'
VERSION='turn68-compact-json-replacement-one-request-v1'
DEPLOYMENT=ROOT/'pipeline_v2/deployments/modal_qwen36_27b/app.py'
EXPECTED_CONFIG={'backend':'xgrammar','disable_any_whitespace':True}


def digest(raw): return sha256(raw).hexdigest()
def read(path): return json.loads(Path(path).read_bytes())
def encoded(value): return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')


def write_once(path,value):
    with Path(path).open('xb') as stream:
        stream.write(encoded(value));stream.flush();os.fsync(stream.fileno())


def sealed(path,value):
    write_once(path,value);write_once(path.with_name(path.name+'.sha256.json'),{'sha256':digest(path.read_bytes())})


def read_sealed(path):
    try:
        valid=read(path.with_name(path.name+'.sha256.json'))=={'sha256':digest(path.read_bytes())}
    except (OSError,ValueError) as exc:raise RuntimeError('Probe artifact missing/partial/unsealed: '+str(path)) from exc
    if not valid:raise RuntimeError('Probe artifact seal differs: '+str(path))
    return read(path)


def bootstrap():
    old_spec=next((OLD/'jobs').glob('*/spec.json'));spec=read(old_spec)
    snapshot=Path(spec['snapshot_root']).resolve()
    sys.dont_write_bytecode=True
    if any(snapshot.rglob('*.pyc')): raise RuntimeError('Frozen snapshot contains cached bytecode')
    for relative,h in spec['snapshot_files'].items():
        path=(snapshot/relative).resolve()
        if not path.is_relative_to(snapshot) or digest(path.read_bytes())!=h:
            raise RuntimeError('Frozen source snapshot changed')
    sys.path.insert(0,str(snapshot))
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport,MODAL_FUNCTION_ID,_load_qwen
    from pipeline_v2.agent_harness.contracts import fingerprint,TransportError
    return spec,old_spec,ModalQwenTransport,MODAL_FUNCTION_ID,_load_qwen,fingerprint,TransportError


def recovery_module():
    definition=importlib.util.spec_from_file_location('compact_recovery',SCRIPT.with_name('recover.py'))
    module=importlib.util.module_from_spec(definition);definition.loader.exec_module(module);return module


def prepare(directory,controller_function_id,*,parent_run_dir,recovery_dir,client_stopped):
    if directory.exists(): raise RuntimeError('Prepare requires a fresh namespace')
    if directory.resolve().is_relative_to(Path(parent_run_dir).resolve())or directory.resolve().is_relative_to(Path(recovery_dir).resolve()):
        raise RuntimeError('Replacement must use a separate fresh namespace')
    recovery=recovery_module();replacement=recovery.replacement_binding(parent_run_dir,recovery_dir,client_stopped)
    if not isinstance(controller_function_id,str)or not controller_function_id.startswith('fu-'):
        raise RuntimeError('Explicit post-deploy hydrated controller function ID required')
    spec,old_spec,Transport,_,_,fingerprint,_=bootstrap()
    failed=read(FAILED);admission=failed['admission'];manifest=failed['manifest'];prompt=admission['cm_prompt_spec']
    original=Path(spec['job_dir'])/'session'/admission['cm_manifest_path']
    body=admission['payload'].encode('utf-8');schema=manifest['schema']
    if (read(original)!=manifest or digest(original.read_bytes())!=admission['cm_manifest_sha256']
            or digest(body)!=prompt['payload_sha256'] or fingerprint(schema)!=prompt['schema_sha256']):
        raise RuntimeError('Historical frozen request differs')
    pins={str(FAILED):digest(FAILED.read_bytes()),str(old_spec):digest(old_spec.read_bytes()),
          str(original):digest(original.read_bytes()),str(SCRIPT):digest(SCRIPT.read_bytes()),
          str(DEPLOYMENT):digest(DEPLOYMENT.read_bytes())}
    pins.update(replacement['parent_inventory']);pins.update(replacement['recovery_inventory'])
    pins[str(SCRIPT.with_name('recover.py'))]=digest(SCRIPT.with_name('recover.py').read_bytes())
    for row in admission['excerpts']:
        path=ROOT/'data/task1_train_files_2026/cases'/row['case_id'];raw=path.read_bytes()
        if digest(raw)!=row['source_hash'] or raw[slice(*row['span_bytes'])].decode('utf-8')!=row['text']:
            raise RuntimeError('Original source bytes changed')
        pins[str(path)]=digest(raw)
    transport=Transport(ROOT/spec['settings']['tokenizer_dir'],remote_factory=lambda:None,wait_seconds=None)
    _,count=transport.verify_frozen_request(body,schema,prompt)
    if count!=6717 or prompt['output_token_cap']!=1024: raise RuntimeError('Probe budget/input drift')
    directory.mkdir(parents=True)
    (directory/'payload.json').write_bytes(body)
    for name,value in [('schema.json',schema),('spec.json',prompt),('provenance.json',admission['excerpts'])]:
        write_once(directory/name,value)
    files={name:digest((directory/name).read_bytes()) for name in ('payload.json','schema.json','spec.json','provenance.json')}
    plan={'version':VERSION,'pins':pins,'files':files,'input_tokens':count,'output_cap':1024,
        'controller_function_id':controller_function_id,'historical_request_id':admission['request_id'],
        'expected_structured_outputs_config':EXPECTED_CONFIG,
        'expected_deployment_source_sha256':digest(DEPLOYMENT.read_bytes()),
        'replacement_authorization':replacement,
        'request_id':digest(encoded([VERSION,admission['request_id'],str(directory)])),
        'model_pin':{k:failed['receipt']['transport_metadata'][k] for k in ('model','revision','vllm_version')},
        'new_request_limit':1,'charged_against_original_remaining_controller_cap':1,
        'original_remaining_before_probe':61,'remaining_after_one_submission':60,
        'schema_fidelity':'Saved manifest schema and canonical hash parity; original RPC JSON object byte-order unavailable. Exact generation reproducibility is not claimed.',
        'tokenizer_dir':str(ROOT/spec['settings']['tokenizer_dir']),
        'limits':'Single response probe only; no survey/retrieval/action dispatch/gold. A completed or unknown admission is never resent.'}
    sealed(directory/'plan.json',plan)
    return {'status':'ready','input_tokens':count,'output_cap':1024,'new_provider_calls':0}


def load(directory):
    plan=read_sealed(directory/'plan.json')
    if plan['version']!=VERSION: raise RuntimeError('Probe version differs')
    for path,h in plan['pins'].items():
        if digest(Path(path).read_bytes())!=h: raise RuntimeError('Probe source/script binding differs: '+path)
    replacement=plan['replacement_authorization'];recovery=recovery_module()
    if (recovery.inventory(Path(replacement['parent_binding']['parent_run_dir']))!=replacement['parent_inventory']
            or recovery.inventory(Path(replacement['recovery_dir']))!=replacement['recovery_inventory']):
        raise RuntimeError('Parent/recovery inventory changed after replacement prepare')
    for name,h in plan['files'].items():
        if digest((directory/name).read_bytes())!=h: raise RuntimeError('Frozen probe bytes differ: '+name)
    spec,_,Transport,_,_,_,_=bootstrap()
    transport=Transport(plan['tokenizer_dir'],remote_factory=lambda:None,wait_seconds=None)
    transport.verify_frozen_request((directory/'payload.json').read_bytes(),read(directory/'schema.json'),read(directory/'spec.json'))
    return plan


def inspect(directory):
    plan=load(directory);admitted=(directory/'admission.json').exists();done=directory/'result.json'
    raw=directory/'raw_provider_result.json'
    if admitted:
        admission=read_sealed(directory/'admission.json')
        if admission['request_id']!=plan['request_id']:raise RuntimeError('Probe admission belongs to another request')
    if (directory/'submission.json').exists():
        if read_sealed(directory/'submission.json')['request_id']!=plan['request_id']:
            raise RuntimeError('Probe submission belongs to another request')
    if raw.exists():read_sealed(raw)
    value=read_sealed(done) if done.exists() else None
    if (directory/'raw_text_metadata.json').exists():
        textmeta=read_sealed(directory/'raw_text_metadata.json')
        if digest((directory/'raw_text.txt').read_bytes())!=textmeta['sha256']:
            raise RuntimeError('Captured raw text hash differs')
    return {'status':value['status'] if value else 'submitted_unknown' if admitted else 'ready',
        'ready_for_first_submission':not admitted and not done.exists() and not (directory/'exclusive.lock').exists(),
        'admitted':admitted,'raw_captured':raw.exists(),'result':value,
        'input_tokens':plan['input_tokens'],'output_cap':plan['output_cap'],
        'new_request_limit':1,'limits':plan['limits']}


@contextmanager
def exclusive(directory):
    path=directory/'exclusive.lock'
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    try:
        os.write(fd,b'one-request exclusive process lock');os.fsync(fd);os.close(fd);fd=None
        yield
    finally:
        if fd is not None:os.close(fd)
        path.unlink()


def load_remote(plan):
    # Hydrate this very instance; the historical frozen loader deliberately pins the old deployment.
    import modal
    from pipeline_v2.agent_harness.modal_qwen import APP_NAME
    remote=modal.Cls.from_name(APP_NAME,'Qwen')()
    method=remote.generate.hydrate()
    if method.object_id!=plan['controller_function_id']:
        raise RuntimeError('Deployed controller function pin differs; no admission/submission')
    return remote


def policy_matches(result,plan):
    policy=result.get('structured_outputs_policy')if isinstance(result,dict)else None
    return (isinstance(policy,dict)and policy.get('config')==plan['expected_structured_outputs_config']
        and policy['config'].get('disable_any_whitespace') is True
        and isinstance(policy.get('xgrammar_version'),str)and bool(policy['xgrammar_version'].strip())
        and policy.get('deployment_source_sha256')==plan['expected_deployment_source_sha256'])


def run(directory,*,remote_factory=None):
    plan=load(directory)
    if (directory/'admission.json').exists() or (directory/'result.json').exists():
        raise RuntimeError('Probe already admitted/completed; no resend including unknown')
    _,_,Base,_,_,_,TransportError=bootstrap()
    class CaptureTransport(Base):
        def _wait_for_result(self,call,receipt,**kwargs):
            call_id=getattr(call,'object_id',None)
            sealed(directory/'submission.json',{'request_id':plan['request_id'],'call_id':call_id,
                'wait_policy':'poll_same_call','host_deadline':None})
            if not isinstance(call_id,str) or not call_id.strip():
                raise TransportError('probe_call_id_missing',unknown=True)
            return super()._wait_for_result(call,receipt,**kwargs)
        def _model_reply(self,result,expected_input_tokens,max_tokens,receipt):
            # Salvage provider usage before any filesystem operation can fail. Validation still belongs to super().
            if isinstance(result,dict):
                for key in ('input_tokens','output_tokens'):
                    value=result.get(key);receipt[key]=value if type(value)is int and value>=0 else None
                seconds=result.get('latency_seconds')
                milliseconds=seconds*1000 if type(seconds)in(int,float) and isfinite(seconds) and seconds>=0 else None
                receipt['latency_ms']=milliseconds if milliseconds is not None and isfinite(milliseconds) else None
                for key in ('finish_reason','model','revision','vllm_version','gpu'):
                    if isinstance(result.get(key),str):receipt[key]=result[key]
            try:
                sealed(directory/'raw_provider_result.json',result)
                if isinstance(result,dict) and isinstance(result.get('text'),str):
                    raw=result['text'].encode('utf-8')
                    with (directory/'raw_text.txt').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
                    sealed(directory/'raw_text_metadata.json',{'sha256':digest(raw),'utf8_bytes':len(raw),
                        'finish_reason':result.get('finish_reason'),'origin':'Actual provider result captured before validation'})
            except BaseException as exc:
                receipt['raw_capture_error_type']=type(exc).__name__
                raise
            receipt['structured_outputs_policy']=result.get('structured_outputs_policy')if isinstance(result,dict)else None
            receipt['compact_json_policy_verified']=policy_matches(result,plan)
            if not receipt['compact_json_policy_verified']:
                raise TransportError('compact_json_policy_mismatch',input_tokens=receipt.get('input_tokens'),
                    output_tokens=receipt.get('output_tokens'),latency_ms=receipt.get('latency_ms'))
            return super()._model_reply(result,expected_input_tokens,max_tokens,receipt)
    with exclusive(directory):
        if (directory/'admission.json').exists() or (directory/'result.json').exists():
            raise RuntimeError('Probe admission already exists; no resend')
        # Real loader hydrates and verifies function pin before admission; no generate call yet.
        remote=remote_factory()if remote_factory is not None else load_remote(plan)
        transport=CaptureTransport(plan['tokenizer_dir'],remote_factory=lambda:remote,wait_seconds=None)
        sealed(directory/'admission.json',{'request_id':plan['request_id'],'input_tokens':6717,'output_cap':1024,
            'controller_function_id':plan['controller_function_id'],'new_request':True,'automatic_retry':False})
        reply=None;error=None;started=perf_counter()
        try:
            reply=transport.send_frozen((directory/'payload.json').read_bytes(),plan['request_id'],
                                       read(directory/'schema.json'),read(directory/'spec.json'))
        except BaseException as exc:error=exc
        transport_elapsed_ms=(perf_counter()-started)*1000
        receipt=transport.receipts[-1] if transport.receipts else {}
        captured=directory/'raw_provider_result.json'
        schema_valid=None;schema_error=None
        if reply is not None:
            from jsonschema import Draft202012Validator
            try:Draft202012Validator(read(directory/'schema.json')).validate(json.loads(reply.action));schema_valid=True
            except Exception as exc:schema_valid=False;schema_error=type(exc).__name__
        value={'status':'received_stop' if reply else 'length_rejected' if str(error)=='modal_incomplete_generation'
            and receipt.get('finish_reason')=='length' else 'unknown' if not isinstance(error,TransportError)
            or error.unknown else 'failure','request_id':plan['request_id'],
            'error':str(error) if error else None,'receipt':receipt,'finish_reason':receipt.get('finish_reason'),
            'observed_transport_elapsed_ms':transport_elapsed_ms,
            'raw_provider_sha256':digest(captured.read_bytes()) if captured.exists() else None,
            'schema_validation_performed':reply is not None,'schema_valid':schema_valid,'schema_error':schema_error,
            'cost':{k:receipt.get(v) for k,v in [('input_tokens','input_tokens'),('output_tokens','output_tokens'),('latency_ms','latency_ms')]},
            'action_dispatched':False,'admission_reserved':1,
            'actual_submission_attempted':receipt.get('submission_attempted'),
            'actual_provider_requests':1 if receipt.get('call_id') else 0 if receipt.get('submission_attempted') is False else None,
            'remaining_original_controller_cap_after_reservation':60,
            'limits':'Raw capture is not a legal decision or full-pipeline result. Length output is never parsed or dispatched.'}
        sealed(directory/'result.json',value)
    return inspect(directory)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('prepare','inspect','run'))
    parser.add_argument('--run-dir',type=Path,default=ROOT/'cache/cjson2');parser.add_argument('--isolated',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--controller-function-id',help='Required on prepare: actual generate.hydrate().object_id after deployment')
    parser.add_argument('--parent-run-dir',type=Path);parser.add_argument('--recovery-dir',type=Path)
    parser.add_argument('--client-stopped',action='store_true',help='AG attests original local polling task is stopped; not automatic proof')
    args=parser.parse_args()
    if (args.command=='prepare')!=(args.controller_function_id is not None):
        parser.error('controller-function-id is required only for prepare')
    if args.command=='prepare':
        if args.parent_run_dir is None or args.recovery_dir is None or not args.client_stopped:
            parser.error('Replacement prepare requires parent-run-dir/recovery-dir/client-stopped')
    elif args.parent_run_dir is not None or args.recovery_dir is not None or args.client_stopped:
        parser.error('Replacement authorization flags belong only to prepare')
    if not args.isolated:
        completed=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(SCRIPT),args.command,
                                  '--run-dir',str(args.run_dir.resolve()),'--isolated']+
                                 (['--controller-function-id',args.controller_function_id,'--parent-run-dir',str(args.parent_run_dir.resolve()),
                                   '--recovery-dir',str(args.recovery_dir.resolve()),'--client-stopped']if args.controller_function_id else []))
        raise SystemExit(completed.returncode)
    directory=args.run_dir.resolve()
    result=prepare(directory,args.controller_function_id,parent_run_dir=args.parent_run_dir,recovery_dir=args.recovery_dir,
                   client_stopped=args.client_stopped) if args.command=='prepare' else inspect(directory) if args.command=='inspect' else run(directory)
    print(json.dumps(result,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
