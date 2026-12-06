"""Same-input restart authorization and replay of an admitted controller call.

No provider is spawned here. Immutable takeover edges require the predecessor
container to be terminal; an unknown spawn without its call ID remains blocked.
"""
from copy import deepcopy
from hashlib import sha256
import os
import re
from pathlib import Path

from .bundle import read_json, write_once
from .effects import CallProxy, UnknownEffectError, encoded

VERSION='cm4-same-input-restart-v1'


def stable_input_id(value):
    """Parse Modal's base input and optional numeric timestamp-attempt suffix.

    Raw IDs remain in immutable grants/edges; this is only an equality key
    within an already matched function call, version and config binding.
    """
    match=re.fullmatch(r'(in-[A-Za-z0-9_-]+)(?::[0-9]+-[0-9]+)?',value)if isinstance(value,str)else None
    if match is None:raise RuntimeError('Malformed Modal input identity')
    return match.group(1)


def runtime_identity():
    import modal
    value={'input_id':modal.current_input_id(),
           'function_call_id':modal.current_function_call_id(),
           'task_id':os.environ.get('MODAL_TASK_ID')}
    validate_identity(value)
    return value


def validate_identity(value):
    if (not isinstance(value,dict) or set(value)!={'input_id','function_call_id','task_id'}
            or any(not isinstance(value[k],str) or not value[k].startswith(prefix)
                   for k,prefix in (('input_id','in-'),('function_call_id','fc-'),('task_id','ta-')))):
        raise RuntimeError('Restart requires trusted Modal invocation identity')
    stable_input_id(value['input_id'])


def task_info(task_id):
    from modal._utils.async_utils import synchronizer
    from modal.client import _Client
    from modal_proto import api_pb2
    @synchronizer.create_blocking
    async def inspect():
        client=await _Client.from_env()
        response=await client.stub.TaskGetInfo(api_pb2.TaskGetInfoRequest(task_id=task_id))
        row=response.info
        return {'task_id':row.id,'app_id':response.app_id,'finished_at':row.finished_at,
                'status':api_pb2.GenericResult.GenericStatus.Name(row.result.status)}
    return inspect()


def admit(owners,key,candidate,identity,config,*,inspect_task=task_info):
    """Atomic initial identity plus immutable, single-successor takeover chain."""
    validate_identity(identity)
    binding=sha256(encoded(config)).hexdigest()
    candidate=deepcopy(candidate)
    candidate['worker_restart']={'version':VERSION,'input_id':identity['input_id'],
        'function_call_id':identity['function_call_id'],'initial_task_id':identity['task_id'],
        'config_sha256':binding}
    if owners.put(key,candidate,skip_if_exists=True):return candidate,False
    grant=owners.get(key)
    frozen=(grant or{}).get('worker_restart',{})
    wanted=candidate['worker_restart']
    if (any(frozen.get(k)!=wanted[k] for k in ('version','function_call_id','config_sha256'))
            or stable_input_id(frozen.get('input_id'))!=stable_input_id(identity['input_id'])):
        raise RuntimeError('Existing grant belongs to another invocation; never resend')
    # The owner nonce is frozen by the first atomic grant, not regenerated on
    # restart. All other authorization fields must match exactly.
    fields=lambda v:{k:x for k,x in v.items()if k not in ('worker_restart','owner')}
    if fields(grant)!=fields(candidate):raise RuntimeError('Restart grant/config changed')
    if 'owner'in candidate:
        old,new=grant.get('owner',{}),candidate['owner']
        if ({k:v for k,v in old.items()if k!='nonce'}!={k:v for k,v in new.items()if k!='nonce'}
                or not isinstance(old.get('nonce'),str) or not old['nonce']):
            raise RuntimeError('Restart owner binding changed')
    predecessor=frozen['initial_task_id'];visited=set()
    current_info=inspect_task(identity['task_id'])
    if (current_info.get('task_id')!=identity['task_id'] or not current_info.get('app_id')
            or type(current_info.get('finished_at'))not in(int,float)or current_info['finished_at']!=0):
        raise RuntimeError('Current task identity unavailable')
    while True:
        if predecessor in visited:raise RuntimeError('Restart takeover chain cycle')
        visited.add(predecessor)
        edge_key=key+':restart-after:'+predecessor
        edge=owners.get(edge_key)
        if edge is not None:
            if (not isinstance(edge,dict) or edge.get('config_sha256')!=binding
                    or edge.get('function_call_id')!=identity['function_call_id']
                    or stable_input_id(edge.get('input_id'))!=stable_input_id(identity['input_id'])):
                raise RuntimeError('Restart takeover edge differs')
            if edge.get('task_id')==identity['task_id']:
                if owners.get(key+':restart-after:'+identity['task_id'])is not None:
                    raise RuntimeError('Current task has already been superseded')
                return grant,True
            predecessor=edge.get('task_id')
            if not isinstance(predecessor,str):raise RuntimeError('Invalid predecessor')
            continue
        if predecessor==identity['task_id']:
            raise RuntimeError('Same container cannot re-enter an existing invocation')
        old=inspect_task(predecessor)
        if (old.get('task_id')!=predecessor or old.get('app_id')!=current_info['app_id']
                or type(old.get('finished_at'))not in(int,float) or old['finished_at']<=0
                or old.get('status')not in ('GENERIC_STATUS_TERMINATED','GENERIC_STATUS_SUCCESS',
                    'GENERIC_STATUS_FAILURE','GENERIC_STATUS_TIMEOUT')):
            raise RuntimeError('Previous writer is not verified terminal; no takeover')
        edge={**identity,'config_sha256':binding,'predecessor_task_id':predecessor,
              'previous_task_terminal':old}
        if owners.put(edge_key,edge,skip_if_exists=True):return grant,True
        # A simultaneous attempt can only win one immutable successor edge.
        # Re-read it and require its own task to be terminal before following.
        visited.remove(predecessor)


def takeover_proof(owners,key,identity,binding):
    validate_identity(identity)
    grant=owners.get(key)
    frozen=(grant or{}).get('worker_restart',{})
    if (frozen.get('version')!=VERSION or frozen.get('function_call_id')!=identity['function_call_id']
            or stable_input_id(frozen.get('input_id'))!=stable_input_id(identity['input_id'])):
        raise RuntimeError('Authenticated takeover invocation differs')
    current=frozen['initial_task_id'];visited=set()
    while current not in visited:
        visited.add(current)
        edge=owners.get(key+':restart-after:'+current)
        if not isinstance(edge,dict):break
        if (edge.get('config_sha256')!=frozen.get('config_sha256')
                or edge.get('function_call_id')!=identity['function_call_id']
                or stable_input_id(edge.get('input_id'))!=stable_input_id(identity['input_id'])
                or edge.get('predecessor_task_id')!=current):
            raise RuntimeError('Authenticated takeover edge differs')
        if edge.get('task_id')==identity['task_id']:
            if owners.get(key+':restart-after:'+identity['task_id'])is not None:
                raise RuntimeError('Current task has already been superseded')
            return {'version':VERSION,'identity':deepcopy(identity),'binding':deepcopy(binding),
                'previous_writer_terminal':True,'previous_task':deepcopy(edge['previous_task_terminal'])}
        current=edge.get('task_id')
    raise RuntimeError('Authenticated takeover edge missing')


def baseline_path(workdir):return Path(workdir)/'worker-invocation-baseline.json'


def _baseline_spec(spec):
    if spec.get('version') in ('cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3'):
        from .configured import portable_spec
        return portable_spec(spec)
    return spec


def save_baseline(workdir,spec,baseline,seed=None,helper_baseline=None):
    value={'version':VERSION,'spec_sha256':sha256(encoded(_baseline_spec(spec))).hexdigest(),
           'controller_baseline':deepcopy(baseline),'seed':deepcopy(seed),
           'helper_baseline':deepcopy(helper_baseline)}
    path=baseline_path(workdir)
    if path.exists():
        if read_json(path)!=value:raise RuntimeError('Original invocation baseline changed')
    else:write_once(path,value)
    return value


def load_baseline(workdir,spec):
    value=read_json(baseline_path(workdir))
    if value.get('version')!=VERSION or value.get('spec_sha256')!=sha256(encoded(_baseline_spec(spec))).hexdigest():
        raise RuntimeError('Restored invocation baseline binding differs')
    return value


def recover_controller(engine,transport,journal,spec,checkpoint,*,resolve_call=None):
    """Finish the exact admitted request before prepare can mark it unknown."""
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.agent_harness.contracts import fingerprint, TransportError
    state=engine.state()
    if state.active_action:raise UnknownEffectError('Interrupted action has no verified result; no automatic replay')
    admission=state.in_flight
    if not admission:
        journal.assert_clean()
        return False
    manifest=engine._manifest(admission)
    body=admission['payload'].encode('utf-8');schema=manifest['schema']
    frozen=manifest.get('cm_prompt_spec')
    if frozen is None:raise UnknownEffectError('Restart requires frozen admitted prompt')
    prompt,tokens=transport.verify_frozen_request(body,schema,frozen)
    cap=frozen['output_token_cap']
    if tokens!=admission['admitted_input_tokens'] or cap!=admission['output_token_cap']:
        raise UnknownEffectError('Restored prompt/token reservation differs')
    payload={'args':[prompt,schema,cap],'kwargs':{}}
    payload_hash=sha256(encoded(payload)).hexdigest()
    candidates=[]
    for path in sorted(journal.directory.glob('*/attempt.json')):
        if journal.is_authorized_abandoned(path.parent):continue
        attempt=read_json(path)
        if (attempt.get('component')=='controller'and attempt.get('method')=='spawn'
                and attempt.get('payload_sha256')==payload_hash and attempt.get('payload')==payload
                and isinstance(attempt.get('controller_request_binding'),dict)
                and attempt['controller_request_binding'].get('request_id')==admission['request_id']):
            candidates.append(path.parent)
    if len(candidates)!=1:raise UnknownEffectError('No unique durable provider attempt for admitted request; no resend')
    folder=candidates[0]
    attempt_path=Path(spec['job_dir'])/'raw_requests'/admission['request_id']/'attempt.json'
    diagnostic=read_json(attempt_path)
    if (diagnostic.get('request_id')!=admission['request_id']
            or diagnostic.get('payload_sha256')!=sha256(body).hexdigest()
            or diagnostic.get('schema_sha256')!=fingerprint(schema)
            or diagnostic.get('output_cap')!=cap
            or diagnostic.get('expected_structured_outputs_policy')!=spec['expected_structured_outputs_policy']):
        raise UnknownEffectError('Admitted raw capture binding differs')
    seal=read_json(attempt_path.with_name('attempt.json.sha256.json'))
    if seal.get('sha256')!=sha256(attempt_path.read_bytes()).hexdigest():
        raise UnknownEffectError('Admitted raw capture seal differs')
    binding={'version':'cm4-controller-effect-request-binding-v1','request_id':admission['request_id'],
        'raw_capture_attempt_sha256':seal['sha256']}
    if read_json(folder/'attempt.json').get('controller_request_binding')!=binding:
        raise UnknownEffectError('Effect attempt is not bound to this admitted raw capture')
    receipt={'request_id':admission['request_id'],'call_id':None,'submission_attempted':True,
        'expected_input_tokens':tokens,'output_token_cap':cap,'recovered_same_call':True}
    if (folder/'returned.json').exists():
        if read_json(folder/'returned.json').get('raw_sha256')!=sha256((folder/'raw.json').read_bytes()).hexdigest():
            raise UnknownEffectError('Recovered provider raw seal differs')
        raw=read_json(folder/'raw.json')
        if (folder/'submission.json').exists():receipt['call_id']=read_json(folder/'submission.json')['call_id']
    else:
        if not(folder/'submission.json').exists():
            raise UnknownEffectError('Provider admission may exist without saved call ID; no resend')
        call_id=read_json(folder/'submission.json').get('call_id')
        if not isinstance(call_id,str)or not call_id.startswith('fc-'):
            raise UnknownEffectError('Invalid same-call recovery ID')
        if resolve_call is None:
            import modal
            resolve_call=modal.FunctionCall.from_id
        receipt['call_id']=call_id
        call=CallProxy(resolve_call(call_id),journal,folder,call_id=call_id)
        raw=ModalQwenTransport._wait_for_result(call,receipt)
    transport.last_call_id=receipt['call_id'];transport.receipts.append(receipt)
    try:
        if not isinstance(raw,dict)or raw.get('structured_outputs_policy')!=spec['expected_structured_outputs_policy']:
            from pipeline_v2.experiments.cm4_modal_runtime.raw_capture import _telemetry
            telemetry=_telemetry(raw,receipt)
            raise TransportError('raw_capture_policy_mismatch',**telemetry)
        reply=ModalQwenTransport._model_reply(raw,tokens,cap,receipt,
            **({'model_profile':spec['configuration']['models']['controller']} if spec.get('configuration') else {}))
    except TransportError as exc:
        engine.reply(admission['request_id'],status='unknown'if exc.unknown else'error',telemetry=exc,
            transport_metadata=receipt,error=str(exc))
    else:
        engine.reply(admission['request_id'],action=reply.action,telemetry=reply,transport_metadata=receipt)
    proof={'version':VERSION,'request_id':admission['request_id'],'effect':folder.name,
           'payload_sha256':payload_hash,'raw_sha256':sha256((folder/'raw.json').read_bytes()).hexdigest(),
           'call_id':receipt['call_id'],'new_provider_calls':0}
    target=Path(spec['workdir'])/'restart-receipts'/admission['request_id']/ 'recovered.json'
    if target.exists():
        if read_json(target)!=proof:raise RuntimeError('Recovered receipt proof changed')
    else:write_once(target,proof)
    checkpoint('worker_restart_admitted_receipt_recovered')
    journal.assert_clean()
    return True
