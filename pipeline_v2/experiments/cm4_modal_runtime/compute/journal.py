"""Durable helper submission journal. Never retry an admitted call without its ID."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from time import time
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from . import storage


class RPCJournal:
    def __init__(self,directory,limits,*,allow_unlimited=False):
        self.directory=Path(directory);self.limits=limits
        for name,caps in limits.items():
            if name not in ('embedding','reranker')or any(
                    not (allow_unlimited and x is None) and (type(x)is not int or x<0)
                    for x in caps.values()):
                raise HarnessError('Finite helper budgets required')
            if 'max_requests'not in caps:raise HarnessError('Helper request cap required')

    @contextmanager
    def lock(self):
        self.directory.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.directory/'writer.sqlite3',timeout=0)
        try:
            db.execute('CREATE TABLE IF NOT EXISTS marker(id INTEGER)');db.commit()
            try:db.execute('BEGIN EXCLUSIVE')
            except sqlite3.OperationalError as exc:raise HarnessError('Materializer already running; no second provider owner')from exc
            yield
        finally:db.close()

    def folder(self,key):
        if not isinstance(key,str)or len(key)!=64 or any(x not in '0123456789abcdef'for x in key):
            raise HarnessError('Helper request key must be SHA256')
        return self.directory/'calls'/key[:16]

    def admissions(self):
        return [storage.read(p)for p in self.directory.glob('calls/*/admission.json')]

    def submit(self,key,component,payload,reservation,spawn):
        if component not in self.limits:raise HarnessError('Component has no approved allowance')
        if (not reservation or any(type(v)is not int or v<0 for v in reservation.values())
                or reservation.get('logical_items',0)<1):raise HarnessError('Explicit per-item reservation required')
        required='input_tokens'if component=='embedding'else'reserved_tokens'
        if type(reservation.get(required))is not int or reservation[required]<1:
            raise HarnessError('Positive component token reservation required: '+required)
        folder=self.folder(key)
        expected={'request_id':key,'component':component,'payload':payload,'payload_sha256':fingerprint(payload),
                  'reservation':reservation}
        with self.lock():
            path=folder/'admission.json'
            if path.exists():
                old=storage.read(path)
                if any(old[k]!=v for k,v in expected.items()):raise HarnessError('Existing admission binding differs')
                if (folder/'submission.json').exists():
                    submission=storage.read(folder/'submission.json')
                    if submission['request_id']!=key:raise HarnessError('Submission binding differs')
                    return submission
                raise HarnessError('Admitted helper has no durable call ID; preserve unknown, do not resend')
            rows=[x for x in self.admissions()if x['component']==component];caps=self.limits[component]
            if caps['max_requests'] is not None and len(rows)>=caps['max_requests']:raise HarnessError('Helper request cap before submission')
            for field,cap in (('input_tokens','max_input_tokens'),('reserved_tokens','max_reserved_tokens'),
                              ('logical_items','max_logical_items')):
                if cap in caps and caps[cap] is not None and sum(x['reservation'].get(field,0)for x in rows)+reservation.get(field,0)>caps[cap]:
                    raise HarnessError('Helper budget before submission: '+cap)
            storage.write(path,{**expected,'admitted_at':time()})
            # If spawn succeeds but the process dies before this write, admission remains unknown.
            call=spawn(payload)
            if not isinstance(getattr(call,'object_id',None),str)or not call.object_id:
                raise HarnessError('Provider did not return a durable call ID')
            submission={'request_id':key,'call_id':call.object_id,'submitted_at':time()}
            storage.write(folder/'submission.json',submission)
            return submission

    def collect(self,key,resolve,validate,wait=None):
        folder=self.folder(key)
        with self.lock():
            admission=storage.read(folder/'admission.json')
            if admission['request_id']!=key:raise HarnessError('Foreign helper admission')
            if (folder/'receipt.json').exists():
                receipt=storage.read(folder/'receipt.json')
                raw=storage.read(folder/'raw.json')
                if receipt['raw_sha256']!=storage.digest(folder/'raw.json'):raise HarnessError('Raw receipt binding differs')
                if receipt['status']!='success':raise HarnessError('Recorded invalid helper response; no resend')
                validate(raw)
                return raw
            submission=storage.read(folder/'submission.json')
            if submission['request_id']!=key or not submission.get('call_id'):raise HarnessError('Missing same-call identity')
            telemetry={'request_id':key,'call_id':submission['call_id']}
            if (folder/'raw.json').exists():raw=storage.read(folder/'raw.json')
            else:
                if wait is None:
                    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
                    wait=lambda call,receipt:ModalQwenTransport._wait_for_result(call,receipt,component=admission['component'])
                raw=wait(resolve(submission['call_id']),telemetry)
                storage.write(folder/'raw.json',raw)
            receipt={**telemetry,'raw_sha256':storage.digest(folder/'raw.json'),
                     'observed_submission_to_receipt_seconds':max(0,time()-submission['submitted_at'])}
            try:validate(raw)
            except Exception as exc:
                storage.write(folder/'receipt.json',{**receipt,'status':'invalid','error_type':type(exc).__name__})
                raise
            storage.write(folder/'receipt.json',{**receipt,'status':'success'})
            return raw

    def usage(self):
        result={}
        for component in self.limits:
            rows=[x for x in self.admissions()if x['component']==component]
            total={'physical_requests':len(rows),'logical_items':sum(x['reservation']['logical_items']for x in rows),
                   'reserved_input_tokens':sum(x['reservation'].get('input_tokens',0)for x in rows),
                   'reserved_pair_tokens':sum(x['reservation'].get('reserved_tokens',0)for x in rows),
                   'known_input_tokens':0,'known_output_tokens':0,'unknown_calls':0,'invalid_calls':0,
                   'unknown_input_calls':0,'unknown_output_calls':0,'unknown_provider_time_calls':0,
                   'completed':0,'provider_seconds':0.0}
            for a in rows:
                folder=self.folder(a['request_id']);rawpath=folder/'raw.json';receiptpath=folder/'receipt.json'
                if not receiptpath.exists():total['unknown_calls']+=1
                else:
                    status=storage.read(receiptpath)['status'];total['completed']+=status=='success';total['invalid_calls']+=status=='invalid'
                if rawpath.exists():
                    raw=storage.read(rawpath)
                    for field in ('input_tokens','output_tokens'):
                        v=raw.get(field,0 if field=='output_tokens'and component=='embedding'else None)
                        if type(v)is int and v>=0:total['known_'+field]+=v
                        else:total['unknown_'+('input'if field=='input_tokens'else'output')+'_calls']+=1
                    v=raw.get('remote_elapsed_seconds',raw.get('inference_seconds'))
                    if type(v)in(int,float)and v>=0:total['provider_seconds']+=v
                    else:total['unknown_provider_time_calls']+=1
                else:
                    total['unknown_input_calls']+=1;total['unknown_output_calls']+=1;total['unknown_provider_time_calls']+=1
            result[component]=total
        return result
