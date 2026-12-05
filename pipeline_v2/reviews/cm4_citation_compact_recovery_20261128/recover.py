"""Explicit cancel/observe of one broken-import call; never submit, retry or dispatch."""
import argparse
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path

CALL_ID='fc-01M8H3KVPRSZEG12P8R2K9T0R9'
VERSION='compact-json-broken-import-cancellation-v1'
SCRIPT=Path(__file__).resolve()


def digest(raw):return sha256(raw).hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def encoded(value):return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('ascii')
def sealed(path,value):
    with path.open('xb')as stream:stream.write(encoded(value));stream.flush();os.fsync(stream.fileno())
    with path.with_name(path.name+'.sha256.json').open('xb')as stream:
        stream.write(encoded({'sha256':digest(path.read_bytes())}));stream.flush();os.fsync(stream.fileno())
def read_sealed(path):
    if read(path.with_name(path.name+'.sha256.json'))!={'sha256':digest(path.read_bytes())}:
        raise RuntimeError('Recovery/parent seal differs: '+str(path))
    return read(path)
def inventory(directory):return {str(p.resolve()):digest(p.read_bytes())for p in directory.rglob('*')if p.is_file()}
def verify(pins):
    for name,h in pins.items():
        if digest(Path(name).read_bytes())!=h:raise RuntimeError('Pinned bytes changed: '+name)


def parent_binding(directory):
    directory=Path(directory).resolve()
    plan=read_sealed(directory/'plan.json');admission=read_sealed(directory/'admission.json');submission=read_sealed(directory/'submission.json')
    if (plan['version']!='turn68-compact-json-one-request-v1' or submission['call_id']!=CALL_ID
            or submission['request_id']!=plan['request_id']or admission['request_id']!=plan['request_id']
            or admission['controller_function_id']!=plan['controller_function_id']
            or admission['input_tokens']!=6717 or admission['output_cap']!=1024
            or plan['remaining_after_one_submission']!=61):
        raise RuntimeError('Only the exact approved broken-import call may be recovered')
    verify(plan['pins']);pins={}
    for name,h in plan['files'].items():
        path=directory/name
        if path.resolve().parent!=directory or digest(path.read_bytes())!=h:raise RuntimeError('Parent frozen payload changed')
        pins[str(path)]=h
    for name in ('plan.json','admission.json','submission.json'):
        for suffix in ('','.sha256.json'):
            path=directory/(name+suffix);pins[str(path)]=digest(path.read_bytes())
    return {'parent_run_dir':str(directory),'request_id':plan['request_id'],'call_id':CALL_ID,'pins':pins}


def load_recovery(parent,out):
    binding=parent_binding(parent);requested=read_sealed(out/'cancel_requested.json')
    if requested['binding']!=binding or requested['policy']!=VERSION:raise RuntimeError('Cancellation binding differs')
    verify(requested['script_pins'])
    return requested


def get_call(call_id):
    import modal
    if call_id!=CALL_ID:raise RuntimeError('Unapproved call ID')
    return modal.FunctionCall.from_id(call_id)


def cancel(parent,out,*,call_factory=None):
    binding=parent_binding(parent);out=Path(out).resolve()
    if out.is_relative_to(Path(parent).resolve()):raise RuntimeError('Recovery output must not modify parent namespace')
    # Fresh output namespace is also the cross-process once guard; never touch the parent's lock.
    out.mkdir(parents=True,exist_ok=False)
    requested={'policy':VERSION,'binding':binding,'script_pins':{str(SCRIPT):digest(SCRIPT.read_bytes())},
        'cancel_requested':True,'terminate_containers':False,'reservation_retained':1,
        'reserved_input_tokens':6717,'reserved_output_tokens':1024,'cost':{'input_tokens':None,'output_tokens':None,'latency_ms':None}}
    sealed(out/'cancel_requested.json',requested)
    error=None;ack=False
    try:
        call=(call_factory or get_call)(CALL_ID);call.cancel(terminate_containers=False);ack=True
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc)}
    result={'policy':VERSION,'call_id':CALL_ID,'cancel_api_acknowledged':ack,'error':error,
        'terminal_cancellation_confirmed':False,'status':'cancel_api_acknowledged_terminal_unknown'if ack else'cancel_api_error_terminal_unknown',
        'cost':requested['cost'],'reservation_retained':1,'action_dispatched':False}
    sealed(out/'cancel_result.json',result);return result


def observe(parent,out,*,call_factory=None):
    out=Path(out).resolve();load_recovery(parent,out)
    observations=out/'observations';observations.mkdir(exist_ok=True)
    index=0
    while True:
        folder=observations/str(index)
        try:folder.mkdir();break
        except FileExistsError:index+=1
    sealed(folder/'observe_requested.json',{'call_id':CALL_ID,'timeout':0,'new_submissions':0})
    value={'call_id':CALL_ID,'status':'unknown','terminal_cancellation_confirmed':False,'action_dispatched':False,
        'cost':{'input_tokens':None,'output_tokens':None,'latency_ms':None},'new_submissions':0}
    try:
        result=(call_factory or get_call)(CALL_ID).get(timeout=0)
        if isinstance(result,dict):
            value['finish_reason']=result.get('finish_reason')
            for key in ('input_tokens','output_tokens'):
                item=result.get(key)
                if type(item)is int and item>=0:value['cost'][key]=item
            seconds=result.get('latency_seconds')
            try:ms=seconds*1000 if type(seconds)in(int,float)and isfinite(seconds)and seconds>=0 else None
            except (OverflowError,ValueError):ms=None
            try:
                if ms is not None and isfinite(ms):value['cost']['latency_ms']=ms
            except (OverflowError,ValueError):pass
        sealed(folder/'provider_result.json',result)
        value.update(status='provider_result_received',raw_sha256=digest((folder/'provider_result.json').read_bytes()))
    except TimeoutError as exc:value.update(status='pending',error_type=type(exc).__name__)
    except BaseException as exc:value.update(error_type=type(exc).__name__,error=str(exc))
    sealed(folder/'observation.json',value);return value


def replacement_binding(parent,out,client_stopped):
    if client_stopped is not True:raise RuntimeError('Explicit AG --client-stopped attestation required')
    out=Path(out).resolve();requested=load_recovery(parent,out);result=read_sealed(out/'cancel_result.json')
    if result.get('cancel_api_acknowledged')is not True or result.get('call_id')!=CALL_ID:
        raise RuntimeError('Exact-call cancellation API acknowledgement required')
    return {'policy':VERSION,'parent_binding':requested['binding'],'parent_inventory':inventory(Path(parent).resolve()),
        'recovery_dir':str(out),'recovery_inventory':inventory(out),'ag_reported_local_client_stopped':True,
        'terminal_cancellation_confirmed':False,'parent_usage':'Unknown unless separately observed; reservation remains charged'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('cancel','observe'))
    parser.add_argument('--run-dir',type=Path,required=True);parser.add_argument('--out-dir',type=Path,required=True)
    args=parser.parse_args();result=(cancel if args.command=='cancel'else observe)(args.run_dir,args.out_dir)
    print(json.dumps(result,indent=2))
    if args.command=='cancel'and result.get('cancel_api_acknowledged')is not True:raise SystemExit(2)


if __name__=='__main__':main()
