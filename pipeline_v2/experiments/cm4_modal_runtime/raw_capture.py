"""Per-request durable controller diagnostics outside frozen solver code.

Captured text is forensic evidence only. The base transport still decides whether
a response is complete, correctly bound, and usable; this wrapper never dispatches.
"""
from hashlib import sha256
from copy import deepcopy
import json
from math import isfinite
import os
from pathlib import Path
import re
from pipeline_v2.checkpoint_tracking import mutation,file_written

VERSION='p3-controller-raw-capture-v1'


def _bytes(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')


@mutation
def _write(path,raw):
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    file_written(path)


def _sealed(path,value):
    raw=_bytes(value);_write(path,raw)
    _write(path.with_name(path.name+'.sha256.json'),_bytes({'sha256':sha256(raw).hexdigest()}))
    return sha256(raw).hexdigest()


def _telemetry(result,receipt):
    if not isinstance(result,dict): return {}
    for name in ('input_tokens','output_tokens'):
        value=result.get(name)
        receipt[name]=value if type(value)is int and value>=0 else None
    seconds=result.get('latency_seconds')
    try:
        ms=float(seconds)*1000 if type(seconds)in(int,float) and seconds>=0 else None
        receipt['latency_ms']=ms if ms is not None and isfinite(ms) else None
    except (OverflowError,ValueError): receipt['latency_ms']=None
    for name in ('finish_reason','model','revision','vllm_version','gpu'):
        if isinstance(result.get(name),str): receipt[name]=result[name]
    return {k:receipt.get(k) for k in ('input_tokens','output_tokens','latency_ms')}


def wrap_transport(base,directory,*,expected_policy=None):
    """Return a subclass compatible with frozen send_frozen/send_structured.

    A durable attempt marker precedes RPC submission. A repeated request ID is
    refused even when the earlier process died before saving its call ID.
    """
    from pipeline_v2.agent_harness.contracts import TransportError,fingerprint
    directory=Path(directory)
    expected_policy=deepcopy(expected_policy)

    class CapturingTransport(base):
        def __init__(self,*args,**kwargs):
            kwargs.setdefault('wait_seconds',None)
            if kwargs['wait_seconds'] is not None:
                raise TransportError('raw_capture_requires_same_call_polling')
            super().__init__(*args,**kwargs)

        def _send(self,payload,request_id,schema,receipt,*,frozen_spec=None):
            if not isinstance(request_id,str) or not re.fullmatch('[0-9a-f]{64}',request_id):
                raise TransportError('raw_capture_invalid_request_id')
            folder=directory/'raw_requests'/request_id
            if folder.exists():
                receipt['raw_capture_error']='existing_attempt'
                raise TransportError('raw_capture_existing_attempt',unknown=True)
            try:
                folder.mkdir(parents=True,exist_ok=False)
                attempt=_sealed(folder/'attempt.json',{'policy':VERSION,'request_id':request_id,
                    'payload_sha256':sha256(payload).hexdigest(),
                    'schema_sha256':fingerprint(schema),
                    'output_cap':(frozen_spec or {}).get('output_token_cap'),
                    'expected_structured_outputs_policy':expected_policy,
                    'schema_serialization':'canonical diagnostic representation; not RPC wire bytes'})
            except BaseException as exc:
                receipt['raw_capture_error']=type(exc).__name__
                raise TransportError('raw_capture_attempt_write_failed',unknown=True) from exc
            receipt['raw_capture']={'policy':VERSION,'directory':folder.relative_to(directory).as_posix(),
                                    'attempt_sha256':attempt}
            return super()._send(payload,request_id,schema,receipt,frozen_spec=frozen_spec)

        def _wait_for_result(self,call,receipt,**kwargs):
            folder=directory/receipt['raw_capture']['directory'];call_id=getattr(call,'object_id',None)
            try:
                receipt['raw_capture']['submission_sha256']=_sealed(folder/'submission.json',
                    {'request_id':receipt['request_id'],'call_id':call_id,
                     'submission_attempted':receipt.get('submission_attempted'),
                     'wait_policy':'poll_same_call','host_deadline':None})
            except BaseException as exc:
                receipt['raw_capture_error']=type(exc).__name__
                raise TransportError('raw_capture_submission_write_failed',unknown=True) from exc
            if not isinstance(call_id,str) or not call_id.strip():
                raise TransportError('raw_capture_missing_call_id',unknown=True)
            return super()._wait_for_result(call,receipt,**kwargs)

        def _model_reply(self,result,expected_input_tokens,max_tokens,receipt):
            # Preserve known provider usage even if diagnostic IO then fails.
            telemetry=_telemetry(result,receipt)
            folder=directory/receipt['raw_capture']['directory']
            try:
                provider_hash=_sealed(folder/'provider_result.json',result)
                capture={'policy':VERSION,'provider_result_sha256':provider_hash,
                         'representation':'captured Python result serialized canonically, not RPC wire bytes',
                         'text_sha256':None,'text_utf8_bytes':None}
                if isinstance(result,dict) and isinstance(result.get('text'),str):
                    text=result['text'].encode('utf-8');_write(folder/'text.txt',text)
                    capture.update(text_sha256=sha256(text).hexdigest(),text_utf8_bytes=len(text))
                receipt['raw_capture'].update(capture)
                receipt['raw_capture']['capture_sha256']=_sealed(folder/'capture.json',capture)
            except BaseException as exc:
                receipt['raw_capture_error']=type(exc).__name__
                raise TransportError('raw_capture_result_write_failed',unknown=True,**telemetry) from exc
            if expected_policy is not None:
                actual_policy=result.get('structured_outputs_policy') if isinstance(result,dict) else None
                receipt['structured_outputs_policy']=deepcopy(actual_policy)
                receipt['compact_json_policy_verified']=actual_policy==expected_policy
                if not receipt['compact_json_policy_verified']:
                    raise TransportError('raw_capture_policy_mismatch',**telemetry)
            return super()._model_reply(result,expected_input_tokens,max_tokens,receipt)

    CapturingTransport.__name__='RawCapturing'+base.__name__
    return CapturingTransport
