"""Append-only timeout continuation of the frozen targeted reranker campaign.

Only AG may execute collect/run. Preparation, validation and evaluation are local.
"""
import argparse
import json
import time
from pathlib import Path
from . import core, replay

VERSION = 'cm4-reranker-targeted-timeoutfix-v1'
INHERITED_CALLS = {
    '4b-inspect':'fc-01M9PWYKKDDWDJK1SATJA1FN31',
    '8b-inspect':'fc-01M9PWYWKDN82VCQS2QH28D4Z5',
    '4b-9dc081ddd437c8a8':'fc-01M9PWZ5XAGJS6XVJQ3Z1618FE',
}


def paths(root):
    base=replay.canonical(root)
    return base, base/'execution', base/'timeoutfix-v1'


def code_pin():
    return core.sha256(Path(__file__).read_bytes()).hexdigest()


def pinned(path):
    return core.sha256(path.read_bytes()).hexdigest()


def load(root):
    base,execution,new=paths(root)
    payload=core.read(base/'input.json');core.validate(payload,root)
    replay.check_owner(payload,root)
    return payload


def historical(root,payload):
    base,execution,new=paths(root)
    expected={c['label']:c for c in replay.cells(payload)[:3]}
    for suffix in ('admission','submission'):
        if {p.name.removesuffix(f'-{suffix}.json') for p in execution.glob(f'*-{suffix}.json')}!=set(expected):
            raise ValueError('Expected exactly three inherited admissions/submissions')
    if {p.name.removesuffix('-receipt.json') for p in execution.glob('*-receipt.json')}!=set(INHERITED_CALLS)-{'4b-9dc081ddd437c8a8'}:
        raise ValueError('Expected two inherited inspector receipts; prepare once before collect')
    for label,cell in expected.items():
        a=core.read(execution/f'{label}-admission.json');s=core.read(execution/f'{label}-submission.json')
        if a['binding']!=replay.binding(payload,cell) or s['binding']!=a['binding'] or s['call_id']!=INHERITED_CALLS[label]:
            raise ValueError('Inherited call identity/binding mismatch')
    for cell in replay.cells(payload)[:2]:
        replay.validate_cell(core.read(execution/f'{cell["label"]}-receipt.json'),payload,cell,execution)
    functions=core.read(execution/'functions.json')
    if set(functions)!=set(core.ARMS) or any(set(v)!={'inspect','score'} for v in functions.values()) or len({v for fs in functions.values() for v in fs.values()})!=4:
        raise ValueError('Malformed inherited functions')
    if any(execution.glob('*-validation-error.json')):
        raise ValueError('Inherited validation error')
    allowed={'functions.json'}|{f'{label}-{suffix}.json' for label in expected for suffix in ('admission','submission','receipt','client','error')}
    if {p.name for p in execution.iterdir()}-allowed:
        raise ValueError('Unknown inherited execution artifact')


def inspector_tokens(execution,payload):
    receipts={arm:core.read(execution/f'{arm}-inspect-receipt.json') for arm in core.ARMS}
    return {c['label']:sum(receipts[c['arm']]['pair_tokens'][c['request_id']]) for c in replay.cells(payload)[2:]}


def prepare(root):
    payload=load(root);base,execution,new=paths(root);historical(root,payload)
    manifest={'version':VERSION,'code_sha256':code_pin(),'input_binding':payload['binding'],
        'base_pins':{name:pinned(base/name) for name in ('input.json','owner.json')},
        'history_pins':{p.name:pinned(p) for p in sorted(execution.iterdir())},
        'inherited_calls':INHERITED_CALLS,'new_cells':replay.cells(payload)[3:],
        'max_new_calls':5,'max_new_pairs':411,'max_new_input_tokens':3366912,
        'max_wait_seconds':1200,'automatic_retries':0,'cost_usd':None,
        'expected_score_input_tokens':inspector_tokens(execution,payload),
        'expected_new_input_tokens':106933}
    if sum(manifest['expected_score_input_tokens'][c['label']] for c in manifest['new_cells'])!=106933:
        raise ValueError('Inspector remaining token total mismatch')
    manifest['binding']=core.digest(manifest)
    new.mkdir(exist_ok=False);core.write(new/'manifest.json',manifest)
    return manifest


def validate(root):
    payload=load(root);base,execution,new=paths(root);m=core.read(new/'manifest.json')
    if (m.get('binding')!=core.digest({k:v for k,v in m.items() if k!='binding'})
            or m['expected_score_input_tokens']!=inspector_tokens(execution,payload)
            or m['expected_new_input_tokens']!=106933
            or sum(m['expected_score_input_tokens'][c['label']] for c in m['new_cells'])!=106933
            or m['version']!=VERSION or m['code_sha256']!=code_pin() or m['input_binding']!=payload['binding']
            or m['inherited_calls']!=INHERITED_CALLS or m['new_cells']!=replay.cells(payload)[3:]
            or (m['max_new_calls'],m['max_new_pairs'],m['max_new_input_tokens'],m['automatic_retries'])!=(5,411,3366912,0)):
        raise ValueError('Continuation code/plan/input drift')
    for name,sha in m['base_pins'].items():
        if pinned(base/name)!=sha:raise ValueError('Base campaign drift')
    for name,sha in m['history_pins'].items():
        if pinned(execution/name)!=sha:raise ValueError('Inherited execution history drift')
    allowed={c['label']:c for c in replay.cells(payload)};seen=set()
    approved=set(INHERITED_CALLS)
    run_claim=new/'run-owner.json'
    if run_claim.exists():
        if core.read(run_claim)!={'manifest_sha256':pinned(new/'manifest.json')}:
            raise ValueError('Continuation owner mismatch')
        approved.update(c['label'] for c in m['new_cells'])
    expected_files={'functions.json'}|set(m['history_pins'])
    for label in approved:
        expected_files.update(f'{label}-{s}.json' for s in ('admission','submission','receipt','client','error','validation-error'))
    if {p.name for p in execution.iterdir()}-expected_files:raise ValueError('Unexpected execution files')
    admissions={p.name.removesuffix('-admission.json') for p in execution.glob('*-admission.json')}
    submissions={p.name.removesuffix('-submission.json') for p in execution.glob('*-submission.json')}
    if not set(INHERITED_CALLS)<=admissions or not admissions<=approved or submissions!=admissions:
        raise ValueError('Unknown/missing admission or admission without saved call ID; never resend')
    for suffix in ('receipt','client','error','validation-error'):
        if not {p.name.removesuffix(f'-{suffix}.json') for p in execution.glob(f'*-{suffix}.json')}<=admissions:
            raise ValueError('Execution artifact without admission')
    for label in admissions:
        cell=allowed[label];a=core.read(execution/f'{label}-admission.json');s=core.read(execution/f'{label}-submission.json')
        if a['binding']!=replay.binding(payload,cell) or s['binding']!=a['binding'] or s['call_id'] in seen:
            raise ValueError('Execution call binding/duplicate mismatch')
        seen.add(s['call_id'])
        if label in INHERITED_CALLS and s['call_id']!=INHERITED_CALLS[label]:raise ValueError('Inherited call changed')
        if label not in INHERITED_CALLS and a.get('continuation_manifest_sha256')!=pinned(new/'manifest.json'):
            raise ValueError('New call lacks continuation admission provenance')
        receipt=execution/f'{label}-receipt.json'
        if receipt.exists():replay.validate_cell(core.read(receipt),payload,cell,execution)
    return payload,m


def paused(root):
    base,execution,new=paths(root)
    if (base/'PAUSE').exists() or (new/'PAUSE').exists():raise ValueError('PAUSE exists')


def wait_call(call,root):
    import modal
    started=time.monotonic()
    while time.monotonic()-started<1200:
        paused(root)
        try:return json.loads(call.get(timeout=10))
        except (TimeoutError,modal.exception.TimeoutError):
            print(f'WAIT {call.object_id} elapsed={time.monotonic()-started:.0f}s',flush=True)
    raise TimeoutError('1200 second wait exhausted; collect saved call only')


def recovery_record(new,label,kind,value):
    # Exclusive sequence files preserve every failed/recovered collection attempt.
    for index in range(10000):
        path=new/f'{label}-{kind}-{index:04d}.json'
        try:core.write(path,value);return
        except FileExistsError:continue
    raise ValueError('Recovery record limit reached')


def collect(root):
    payload,m=validate(root);replay.target();base,execution,new=paths(root)
    import modal
    for cell in replay.cells(payload):
        label=cell['label'];submission=execution/f'{label}-submission.json';receipt=execution/f'{label}-receipt.json'
        if not submission.exists() or receipt.exists():continue
        paused(root);saved=core.read(submission);started=time.monotonic()
        try:
            value=wait_call(modal.FunctionCall.from_id(saved['call_id']),root)
            # Save raw receipt before validation; never erase evidence on validation failure.
            core.write(receipt,value);replay.validate_cell(value,payload,cell,execution)
            recovery_record(new,label,'collection',{'status':'SUCCESS','call_id':saved['call_id'],
                'elapsed_seconds':time.monotonic()-started,'input_tokens':value.get('input_tokens'),'cost_usd':None})
        except Exception as error:
            recovery_record(new,label,'collection',{'status':'FAILED_OR_UNKNOWN','call_id':saved['call_id'],
                'elapsed_seconds':time.monotonic()-started,'error':f'{type(error).__name__}: {error}',
                'input_tokens':None,'cost_usd':None});raise
    validate(root)
    return status(root)


def run(root):
    payload,m=validate(root);replay.target();paused(root);base,execution,new=paths(root)
    # All three inherited calls must be collected and valid before new admission.
    for cell in replay.cells(payload)[:3]:
        replay.validate_cell(core.read(execution/f'{cell["label"]}-receipt.json'),payload,cell,execution)
    if any((execution/f'{c["label"]}-admission.json').exists() for c in m['new_cells']):
        raise ValueError('Continuation already admitted work; collect only, never rerun')
    core.write(new/'run-owner.json',{'manifest_sha256':pinned(new/'manifest.json')})
    import modal
    functions=core.read(execution/'functions.json');methods={}
    for arm,mod in core.ARMS.items():
        method=modal.Cls.from_name(mod.APP_NAME,'Replay'+arm.upper(),environment_name='main')().score
        if method.hydrate().object_id!=functions[arm]['score']:raise ValueError('Actual Modal function ID drift')
        methods[arm]=method
    by_id={r['id']:r for r in payload['requests']}
    for cell in m['new_cells']:
        validate(root);paused(root);label=cell['label'];method=methods[cell['arm']]
        if method.object_id!=functions[cell['arm']]['score']:raise ValueError('Function changed')
        core.write(execution/f'{label}-admission.json',{'binding':replay.binding(payload,cell),'at_unix':time.time(),
            'continuation_manifest_sha256':pinned(new/'manifest.json')})
        started=time.monotonic()
        try:
            call=method.spawn(replay.wire(by_id[cell['request_id']],cell['arm']),payload['binding'])
            core.write(execution/f'{label}-submission.json',{'binding':replay.binding(payload,cell),'call_id':call.object_id})
            print(f'SUBMITTED {label} {call.object_id}',flush=True)
            value=wait_call(call,root);core.write(execution/f'{label}-receipt.json',value)
            replay.validate_cell(value,payload,cell,execution)
        except Exception as error:
            core.write(execution/f'{label}-error.json',{'status':'FAILED_OR_UNKNOWN','error':f'{type(error).__name__}: {error}',
                'elapsed_seconds':time.monotonic()-started,'input_tokens':None,'cost_usd':None});raise
        finally:core.write(execution/f'{label}-client.json',{'elapsed_seconds':time.monotonic()-started})
    replay.load_scores(payload,root)
    core.write(new/'complete.json',{'status':'COMPLETE','manifest_sha256':pinned(new/'manifest.json')})


def status(root):
    base,execution,new=paths(root)
    return {'version':VERSION,'continuation_claimed':(new/'run-owner.json').exists(),
        'continuation_paused':(new/'PAUSE').exists(), 'historical_and_new_execution':replay.status(root),
        'recovery_records':[{'path':p.name,'record':core.read(p)} for p in sorted(new.glob('*-collection-*.json'))]}


def evaluate(root,gold=None):
    payload,m=validate(root);base,execution,new=paths(root)
    scores=replay.load_scores(payload,root)
    scores['baseline']={r['id']:r['baseline_scores'] for r in payload['requests']}
    truth=core.read(gold or Path(root)/'data/task1_train_files_2026/clean_task1_train_labels_2026.json')['016438.txt']
    report=core.comparison(payload,scores,truth);report['continuation']=status(root)
    report['usage_receipts']=[core.read(p) for p in sorted(execution.glob('*-receipt.json'))]
    report['manifest_sha256']=pinned(new/'manifest.json')
    path=new/'evaluation.json'
    if path.exists():
        if core.read(path)!=report:raise ValueError('Existing evaluation differs; preserve it')
    else:core.write(path,report)
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['prepare','validate','collect','run','evaluate','status'])
    p.add_argument('--root',type=Path,default=core.root_default());p.add_argument('--gold',type=Path)
    a=p.parse_args(argv);root=a.root.resolve()
    if a.command=='evaluate':result=evaluate(root,a.gold)
    elif a.command=='validate':
        payload,m=validate(root);result={'status':'PASS_OFFLINE','input_binding':payload['binding'],'max_new_calls':m['max_new_calls']}
    else:result=globals()[a.command](root)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
