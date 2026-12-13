"""AG-only execution against existing Modal deployments; zero automatic retry."""
import json
import os
import time
from pathlib import Path
from . import core


def canonical(root):
    return Path(root).resolve()/core.CACHE


def cells(payload):
    return [{'label':f'{arm}-inspect','arm':arm,'operation':'inspect','request_id':None}
            for arm in core.ARMS] + [
            {'label':f'{arm}-{r["id"]}','arm':arm,'operation':'score','request_id':r['id']}
            for arm in core.ARMS for r in payload['requests']]


def pins():
    return {n:core.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ('core.py','replay.py','cli.py')}


def manifest(payload):
    return {'input_binding':payload['binding'],'runtime_pins':pins(),'cells':cells(payload),
            'max_calls':8,'automatic_retries':0,'max_wait_seconds_per_call':1200,
            'max_input_tokens':2*232*8192,'cost_usd':None}


def target():
    if os.environ.get('MODAL_TOKEN_ID') or os.environ.get('MODAL_TOKEN_SECRET'):
        raise ValueError('Ambient token override')
    if os.environ.get('MODAL_PROFILE')!='ducvan122006' or os.environ.get('MODAL_ENVIRONMENT')!='main':
        raise ValueError('Require explicit ducvan122006/main')


def check_owner(payload, root):
    directory = canonical(root); expected = manifest(payload)
    owner = core.read(directory/'owner.json')
    if owner != expected:
        raise ValueError('Campaign owner/runtime drift')
    return directory/'execution'


def paused(root):
    if (canonical(root)/'PAUSE').exists():
        raise ValueError('PAUSE exists; no new calls or waits')


def wait_call(call, root):
    import modal
    start = time.monotonic()
    while time.monotonic()-start < 1200:
        paused(root)
        try:
            return json.loads(call.get(timeout=10))
        except modal.exception.TimeoutError:
            print(f'WAIT {call.object_id} elapsed={time.monotonic()-start:.0f}s', flush=True)
    raise TimeoutError('1200s bound reached; collect saved call only')


def binding(payload, cell):
    return {'input_binding':payload['binding'],**cell}


def call_remote(method, args, payload, cell, root):
    directory = check_owner(payload,root); label = cell['label']; paused(root)
    core.write(directory/f'{label}-admission.json',{'binding':binding(payload,cell),'at_unix':time.time()})
    start=time.monotonic()
    try:
        call=method.spawn(*args)
        core.write(directory/f'{label}-submission.json',{'binding':binding(payload,cell),'call_id':call.object_id})
        print(f'SUBMITTED {label} {call.object_id}',flush=True)
        value=wait_call(call,root)
        core.write(directory/f'{label}-receipt.json',value)
        return value
    except Exception as error:
        core.write(directory/f'{label}-error.json',{'status':'FAILED_OR_UNKNOWN','error':f'{type(error).__name__}: {error}',
            'input_tokens':None,'cost_usd':None,'elapsed_seconds':time.monotonic()-start})
        raise
    finally:
        core.write(directory/f'{label}-client.json',{'elapsed_seconds':time.monotonic()-start})


def validate_cell(value,payload,cell,directory):
    arm=cell['arm']
    if cell['operation']=='inspect': return core.inspect_valid(value,payload,arm)
    inspector=core.read(directory/f'{arm}-inspect-receipt.json')
    core.inspect_valid(inspector,payload,arm)
    request=next(r for r in payload['requests'] if r['id']==cell['request_id'])
    return core.receipt_valid(value,request,payload,arm,inspector)


def wire(request, arm):
    # Existing 4B worker hashes source metadata; 8B uses the smaller wire contract.
    if arm == '8b':
        return core.eight.wire_request(request)
    return {key:request[key] for key in ('id','query','documents','passages','prepared_binding','request_sha256')}


def run(payload,root):
    core.validate(payload,root); target(); paused(root)
    base=canonical(root); directory=base/'execution'
    # Exclusive owner claim fences every possible output path and survives failure.
    core.write(base/'owner.json',manifest(payload))
    directory.mkdir(exist_ok=False)
    import modal
    methods={}; functions={}
    for arm,mod in core.ARMS.items():
        inspect=modal.Cls.from_name(mod.APP_NAME,'TokenInspector',environment_name='main')().inspect
        score=modal.Cls.from_name(mod.APP_NAME,'Replay'+arm.upper(),environment_name='main')().score
        methods[arm]={'inspect':inspect,'score':score}
        functions[arm]={op:m.hydrate().object_id for op,m in methods[arm].items()}
    if len({v for fs in functions.values() for v in fs.values()})!=4:
        raise ValueError('Function IDs must be distinct')
    core.write(directory/'functions.json',functions)
    by_id={r['id']:r for r in payload['requests']}
    for cell in cells(payload):
        arm,op=cell['arm'],cell['operation']; method=methods[arm][op]
        if method.object_id!=functions[arm][op]: raise ValueError('Function changed')
        args=([wire(r,arm) for r in payload['requests']],payload['binding']) if op=='inspect' else (wire(by_id[cell['request_id']],arm),payload['binding'])
        value=call_remote(method,args,payload,cell,root)
        try:
            validate_cell(value,payload,cell,directory)
        except Exception as error:
            core.write(directory/f'{cell["label"]}-validation-error.json',{'status':'INVALID_RECEIPT','error':f'{type(error).__name__}: {error}'})
            raise
    load_scores(payload,root)
    core.write(directory/'complete.json',{'status':'COMPLETE','input_binding':payload['binding']})


def collect(payload,root):
    core.validate(payload,root);target();directory=check_owner(payload,root)
    import modal
    allowed={c['label']:c for c in cells(payload)};seen=set()
    for path in sorted(directory.glob('*-admission.json'),key=lambda p:(not p.name.endswith('inspect-admission.json'),p.name)):
        label=path.name.removesuffix('-admission.json');cell=allowed.get(label)
        if cell is None or core.read(path)['binding']!=binding(payload,cell):raise ValueError('Unknown admission')
        sub=directory/f'{label}-submission.json'
        if not sub.exists():raise ValueError('Admission without saved call ID; outcome unknown, never resend')
        submission=core.read(sub)
        if submission['binding']!=binding(payload,cell) or submission['call_id'] in seen:raise ValueError('Submission mismatch')
        seen.add(submission['call_id']);receipt=directory/f'{label}-receipt.json'
        if not receipt.exists():
            value=wait_call(modal.FunctionCall.from_id(submission['call_id']),root);core.write(receipt,value)
        try:
            validate_cell(core.read(receipt),payload,cell,directory)
        except Exception as error:
            error_path=directory/f'{label}-validation-error.json'
            if not error_path.exists():core.write(error_path,{'status':'INVALID_RECEIPT','error':f'{type(error).__name__}: {error}'})
            raise
    return status(root)


def load_scores(payload,root):
    directory=check_owner(payload,root);out={};seen=set()
    expected={c['label'] for c in cells(payload)}
    for suffix in ('admission','submission','receipt'):
        if {p.name.removesuffix(f'-{suffix}.json') for p in directory.glob(f'*-{suffix}.json')}!=expected:
            raise ValueError('Incomplete or extra execution cells')
    for cell in cells(payload):
        label=cell['label'];a=core.read(directory/f'{label}-admission.json');s=core.read(directory/f'{label}-submission.json')
        if a['binding']!=binding(payload,cell) or s['binding']!=a['binding'] or s['call_id'] in seen:raise ValueError('Call provenance mismatch')
        seen.add(s['call_id']);v=core.read(directory/f'{label}-receipt.json');validate_cell(v,payload,cell,directory)
        if cell['operation']=='score':out.setdefault(cell['arm'],{})[cell['request_id']]=v['scores']
    return out


def status(root):
    directory=canonical(root)/'execution'
    return {'paused':(canonical(root)/'PAUSE').exists(),'claimed':(canonical(root)/'owner.json').exists(),
            'client_records':[{'path':p.name, 'record':core.read(p)} for suffix in ('admission','submission','error','client') for p in sorted(directory.glob(f'*-{suffix}.json'))],
            'validation_errors':[core.read(p) for p in sorted(directory.glob('*-validation-error.json'))],
            'calls':[{ 'label':p.name.removesuffix('-admission.json'),
                'submission':core.read(p.with_name(p.name.replace('-admission','-submission'))) if p.with_name(p.name.replace('-admission','-submission')).exists() else None,
                'receipt':p.with_name(p.name.replace('-admission','-receipt')).exists(),
                'error':core.read(p.with_name(p.name.replace('-admission','-error'))) if p.with_name(p.name.replace('-admission','-error')).exists() else None}
                for p in sorted(directory.glob('*-admission.json'))]}
