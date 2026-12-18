"""Externally anchored reconciliation evidence; absence is never a proof."""
import base64,hmac,json,math
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from .legacy_snapshot import digest,contained

class BlockedProof(ValueError):
    pass

def request_id(arm,scorer):
    return fingerprint([scorer[k] for k in ('app_name','model','revision','instruction','max_tokens','batch_size','function_id')]+[arm['query'],arm['documents']])

def verify(envelope,state,kind,row):
    if not isinstance(envelope,dict) or set(envelope)!={'issuer','payload','signature'} or not isinstance(envelope['payload'],dict):
        raise BlockedProof('BLOCKED_UNKNOWN: malformed evidence envelope')
    policy=state['policy'];payload=envelope['payload']
    issuer=policy['issuers'].get(envelope['issuer'])
    if not issuer or kind not in issuer['kinds'] or issuer['mode']!=policy['mode']:
        raise BlockedProof('BLOCKED_UNKNOWN: untrusted issuer/scope')
    arm=state['arms'][row['logical']]
    expected=dict(policy_sha256=state['policy_sha256'],kind=kind,parent_digest=state['parent_digest'],parent_key=state['parent_key'],
        attempt_id=row['id'],logical_id=row['logical'],request_id=request_id(arm,state['bundle']['scorer']),
        backend=policy['backend'],mode=policy['mode'])
    if any(payload.get(k)!=v for k,v in expected.items()):
        raise BlockedProof('BLOCKED_UNKNOWN: evidence binding mismatch')
    key_path=Path(issuer['key_path']).resolve()
    if contained(key_path,state['snapshot']) or (policy.get('registry_root') and contained(key_path,policy['registry_root'])) or digest(key_path)!=issuer['key_sha256']:
        raise BlockedProof('BLOCKED_UNKNOWN: issuer key anchor mismatch')
    encoded=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    try:
        signature=base64.b64decode(envelope['signature'],validate=True)
        if issuer['algorithm']=='HMAC-SHA256' and policy['mode']=='mock':
            if not hmac.compare_digest(hmac.new(key_path.read_bytes(),encoded,sha256).digest(),signature):
                raise ValueError('MAC mismatch')
        elif issuer['algorithm']=='Ed25519' and policy['mode']=='real':
            try:
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            except ImportError as error:
                raise BlockedProof('BLOCKED_PROOF_CAPABILITY: Ed25519 verifier unavailable') from error
            Ed25519PublicKey.from_public_bytes(key_path.read_bytes()).verify(signature,encoded)
        else:
            raise BlockedProof('BLOCKED_UNKNOWN: algorithm/mode mismatch')
    except BlockedProof:
        raise
    except Exception as error:
        raise BlockedProof('BLOCKED_UNKNOWN: signature verification failed') from error
    return payload

def policy_scope(state):
    return state['policy'].get('backend_auth_scope')

def nonempty(record,fields):
    if not isinstance(record,dict) or any(not isinstance(record.get(k),str) or not record[k].strip() for k in fields):
        raise BlockedProof('BLOCKED_UNKNOWN: incomplete independent evidence')

def decision(state,proof):
    """No caller-provided safe boolean or task count can unlock this function."""
    if len(state['unresolved'])!=1:
        raise BlockedProof('BLOCKED_UNKNOWN: expected one interrupted attempt')
    row=state['unresolved'][0]
    if not proof:return {'status':'BLOCKED_UNKNOWN','reason':'No independent evidence','row':row}
    if not isinstance(proof,dict) or set(proof)!={'capture','resolution'}:
        raise BlockedProof('BLOCKED_UNKNOWN: evidence packet required')
    capture=verify(proof['capture'],state,'CAPTURE_INTEGRITY',row)
    nonempty(capture.get('records'),('writer_stop_id','storage_epoch','rollback_source','rollback_start_event','rollback_end_event'))
    records=capture['records']
    if records.get('rollback_result')!='NO_ROLLBACK' or records.get('files_digest')!=fingerprint(state['manifest']['files']):
        raise BlockedProof('BLOCKED_UNKNOWN: capture completeness/rollback unresolved')
    expected_wal={k:v for k,v in state['manifest']['files'].items() if k.endswith(('-wal','-shm'))}
    if records.get('wal_inventory')!=expected_wal:
        raise BlockedProof('BLOCKED_UNKNOWN: WAL inventory mismatch')
    evidence=proof['resolution'];kind=evidence['payload'].get('kind')
    payload=verify(evidence,state,kind,row)
    directory=Path(state['snapshot'])/state['manifest']['measurement']/'attempts'/row['id']
    if kind=='COLLECT_CALL':
        nonempty(payload.get('records'),('call_id','backend_locator','request_confirmation_id'))
        known_calls={v['receipt']['call_id'] for v in state['success'].values()}
        if payload['records']['call_id'] in known_calls:
            raise BlockedProof('BLOCKED_UNKNOWN: call already belongs to parent success')
        for path in directory.rglob('submission.json'):
            from .contracts import read
            submission=read(path)
            if submission.get('call_id')!=payload['records']['call_id'] or submission.get('request_id',payload['request_id'])!=payload['request_id']:
                raise BlockedProof('BLOCKED_UNKNOWN: conflicting saved submission')
        checksum=payload['records'].get('local_receipt_sha256')
        if checksum is not None and (not isinstance(checksum,str) or len(checksum)!=64 or any(c not in '0123456789abcdef' for c in checksum.lower())):
            raise BlockedProof('BLOCKED_UNKNOWN: invalid signed local receipt checksum')
        return dict(status='COLLECT_ONLY',row=row,call_id=payload['records']['call_id'],local_receipt_sha256=checksum,evidence_binding=fingerprint(proof))
    if kind=='BEFORE_SPAWN':
        nonempty(payload.get('records'),('monitor_source','stop_event_id','process_identity','dispatch_audit_sha256','stop_timestamp_utc'))
        try:
            stamp=datetime.fromisoformat(payload['records']['stop_timestamp_utc'].replace('Z','+00:00'))
            window=state['policy']['dispatch_window']
            lower=datetime.fromisoformat(window['start_utc'].replace('Z','+00:00'))
            upper=datetime.fromisoformat(window['end_utc'].replace('Z','+00:00'))
            if stamp.utcoffset() is None or lower.utcoffset() is None or upper.utcoffset() is None or not lower<=stamp<=upper:
                raise ValueError('Stop witness outside pinned dispatch window')
        except (KeyError,TypeError,ValueError) as error:
            raise BlockedProof('BLOCKED_UNKNOWN: invalid before-spawn timeline') from error
        if payload['records']['dispatch_audit_sha256']!=state['policy']['dispatch_audit_sha256']:
            raise BlockedProof('BLOCKED_UNKNOWN: unapproved dispatch code audit')
        if payload['records'].get('phase') not in ('BEFORE_ADMISSION','AFTER_ADMISSION_BEFORE_SPAWN','HYDRATE_METADATA'):
            raise BlockedProof('BLOCKED_UNKNOWN: stop not independently before spawn')
        admissions=list(directory.rglob('admission.json'))
        phase=payload['records']['phase']
        if phase in ('BEFORE_ADMISSION','HYDRATE_METADATA') and admissions:
            raise BlockedProof('BLOCKED_UNKNOWN: admission contradicts independently reported phase')
        if phase=='AFTER_ADMISSION_BEFORE_SPAWN':
            if len(admissions)!=1:raise BlockedProof('BLOCKED_UNKNOWN: witnessed admission missing or ambiguous')
            from .contracts import read
            admission=read(admissions[0]);arm=state['arms'][row['logical']];scorer=state['bundle']['scorer']
            expected=dict(request_id=request_id(arm,scorer),function_id=scorer['function_id'],model=scorer['model'],revision=scorer['revision'],pair_count=len(arm['documents']))
            if any(admission.get(k)!=v for k,v in expected.items()):
                raise BlockedProof('BLOCKED_UNKNOWN: witnessed admission binding mismatch')
    elif kind=='BACKEND_NEGATIVE':
        records=payload.get('records',{})
        nonempty(records,('export_source','start_utc','end_utc','retention_start_utc','clock_skew_bound','auth_scope','pagination_root'))
        if not policy_scope(state) or records['auth_scope']!=policy_scope(state):
            raise BlockedProof('BLOCKED_UNKNOWN: backend authorization scope mismatch')
        pages=records.get('pages')
        if not isinstance(pages,list) or not pages or pages[0].get('cursor') is not None or pages[-1].get('next_cursor') is not None:
            raise BlockedProof('BLOCKED_UNKNOWN: incomplete pagination')
        for left,right in zip(pages,pages[1:]):
            if not left.get('next_cursor') or left['next_cursor']!=right.get('cursor'):
                raise BlockedProof('BLOCKED_UNKNOWN: pagination gap')
        cursors=[page.get('cursor') for page in pages]
        if len(cursors)!=len(set(cursors)):
            raise BlockedProof('BLOCKED_UNKNOWN: pagination cycle')
        def timestamp(value):
            parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
            if parsed.utcoffset() is None:raise ValueError('UTC offset required')
            return parsed.timestamp()
        try:
            start,end,retention=(timestamp(records[k]) for k in ('start_utc','end_utc','retention_start_utc'))
            window=state['policy']['dispatch_window']
            lower,upper=(timestamp(window[k]) for k in ('start_utc','end_utc'))
            skew=records['clock_skew_seconds']
            if type(skew) not in (int,float) or not math.isfinite(skew) or skew<0 or skew>window['max_clock_skew_seconds']:
                raise ValueError('Unbounded clock skew')
            if not retention<=start<=lower-skew<=upper+skew<=end:
                raise ValueError('Insufficient temporal coverage')
        except (KeyError,TypeError,ValueError) as error:
            raise BlockedProof('BLOCKED_UNKNOWN: invalid backend time coverage') from error
        known={(v['receipt']['call_id'],v['receipt'].get('request_id',request_id(state['arms'][key],state['bundle']['scorer']))) for key,v in state['success'].items()}
        observed={(call['call_id'],call['request_id']) for page in pages for call in page['calls']}
        identities={}
        for call,request in observed:
            if call in identities and identities[call]!=request:
                raise BlockedProof('BLOCKED_UNKNOWN: backend call has conflicting request identities')
            identities[call]=request
        if not known<=observed:
            raise BlockedProof('BLOCKED_UNKNOWN: missing known-call positive controls')
        requested=request_id(state['arms'][row['logical']],state['bundle']['scorer'])
        if any(call['request_id']==requested for page in pages for call in page['calls']):
            raise BlockedProof('BLOCKED_UNKNOWN: backend evidence contains interrupted request')
        if records.get('window_relation')!='COVERS_DISPATCH_TO_CONFIRMED_STOP_WITH_SKEW':
            raise BlockedProof('BLOCKED_UNKNOWN: temporal coverage unproved')
    else:
        raise BlockedProof('BLOCKED_UNKNOWN: unsupported resolution')
    # Contradictory send evidence wins over an absence/negative attestation.
    forbidden={'submission.json','raw_receipt.json','server_receipt.json','result.json','failure.json'}
    if any(p.name in forbidden for p in directory.rglob('*') if p.is_file()):
        raise BlockedProof('BLOCKED_UNKNOWN: conflicting send evidence')
    return dict(status='PRE_SEND_PROVEN',row=row,evidence_binding=fingerprint(proof))

