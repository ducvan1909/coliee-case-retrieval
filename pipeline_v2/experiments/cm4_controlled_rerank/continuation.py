"""Continuation journal. Parent data is never opened for writing."""
import json,sqlite3,uuid,time,os
from pathlib import Path
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import read,logical_id,costs,validate
from .engine import locked,identity,receipt_valid,signature,managed,_connections
from .transport import durable,MockTransport,RealTransport
from .legacy_snapshot import audit,contained,canonical,digest,validate_receipt
from .reconciliation_proof import decision,request_id

def load_context(config_path):
    config=read(config_path)
    if config.get('replacement_b',{}).get('mode')=='real':
        from .replacement import real_audit
        state=real_audit(config)
    else:
        state=audit(config['snapshot'],config['capture'],config['inventory'],config['policy'])
    proof=read(config['proof']) if config.get('proof') else None
    from .replacement import enforce_real_registry, decision as replacement_decision
    enforce_real_registry(state)
    resolution=replacement_decision(config,state) if config.get('replacement_b') else decision(state,proof)
    return config,state,resolution

def known_results(state,recovered=None):
    result=dict(state['success'])
    if recovered:
        row=state['unresolved'][0]
        result[row['logical']]={'receipt':recovered,'attempt_id':row['id'],'origin':'recovered_parent'}
    return result

def forecast(state,resolution,recovered=None):
    if resolution['status']=='BLOCKED_UNKNOWN':
        return {'status':'BLOCKED_UNKNOWN','new_calls':0}
    if resolution['status']=='COLLECT_ONLY' and recovered is None:
        return {'status':'COLLECT_ONLY','new_calls':0,'call_id':resolution['call_id']}
    known=known_results(state,recovered)
    signatures={signature(state['arms'][key],state['bundle']) for key in known}
    totals={key:0 for key in ('requests','pairs','batches','tokens','attempts','retries')}
    aliases=0;missing=[];arm_forecast=[]
    for arm in state['bundle']['arms']:
        logical=logical_id(arm,state['bundle']['scorer'])
        if logical in known:continue
        missing.append(logical);sig=signature(arm,state['bundle'])
        item={'logical_id':logical,'variant':arm['variant'],'request_id':request_id(arm,state['bundle']['scorer']),'reservation':costs(arm),'raw_tokens':sum(arm['pair_tokens'])}
        if sig in signatures:
            aliases+=1;arm_forecast.append(dict(item,action='ALIAS'));continue
        arm_forecast.append(dict(item,action='REPLACEMENT' if resolution['status']=='REPLACEMENT_AUTHORIZED' and logical==state['unresolved'][0]['logical'] else 'SEND'))
        signatures.add(sig)
        for key in totals:totals[key]+=costs(arm)[key]
    parent_completed={key:sum(json.loads(row['reservation'])[key] for row in state['rows'] if row['state']=='SUCCESS') for key in totals}
    for key in ('requests','pairs','batches','tokens'):
        recovered_cost=costs(state['arms'][state['unresolved'][0]['logical']])[key] if recovered else 0
        if parent_completed[key]+recovered_cost+totals[key]!=state['bundle']['budget'][key]:
            raise ValueError('Parent and remaining budget do not reconcile: '+key)
    return dict(status='READY',remaining_reservations=totals,remaining_logical=len(missing),
        remaining_aliases=aliases,per_arm=arm_forecast,raw_tokens=sum(a['raw_tokens'] for a in arm_forecast if a['action']!='ALIAS'),parent_completed=parent_completed,parent_intents=len(state['rows']),
        resolved_parent_intent=state['unresolved'][0]['id'],parent_intent_disposition='RECEIPT_RECOVERED' if recovered else ('UNKNOWN_REPLACED' if resolution['status']=='REPLACEMENT_AUTHORIZED' else 'PROVEN_NOT_SENT'),
        total_historical_intents=len(state['rows'])+totals['attempts'],missing=missing)

def child_database(child):
    db=sqlite3.connect(child/'continuation.sqlite3')
    db.row_factory=sqlite3.Row
    if _connections.get() is not None:_connections.get().append(db)
    db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
    return db

def registry_claim(state,child,binding,create,mark_ready=False):
    root=Path(state['policy']['registry_root']).resolve()
    if contained(root,state['snapshot']) or contained(child,root) or contained(root,child):
        raise ValueError('Registry must be external to parent and child')
    root_existed=root.exists()
    if not create and not root_existed:
        raise ValueError('Registry missing; reconciliation required')
    with locked(root):
        path=root/'registry.sqlite3'
        guard=root/(state['parent_key']+'.claim.json')
        expected=(canonical(child),binding)
        guard_value={'parent':state['parent_key'],'child':expected[0],'binding':binding}
        existed=path.exists()
        if not existed and (root_existed or not create or guard.exists() or (child/'manifest.json').exists()):
            raise ValueError('Registry journal lost; do not recreate authority')
        db=sqlite3.connect(path)
        try:
            db.execute('PRAGMA synchronous=FULL')
            if existed:
                if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                    raise ValueError('Registry integrity failed')
                if not {'claims','dispatch_fences'} <= {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
                    raise ValueError('Registry schema lost')
            else:
                db.execute('CREATE TABLE claims (parent TEXT PRIMARY KEY, child TEXT NOT NULL, binding TEXT NOT NULL, ready INTEGER NOT NULL)')
                db.execute('CREATE TABLE dispatch_fences (parent TEXT NOT NULL, attempt TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(parent,attempt))')
            row=db.execute('SELECT child,binding,ready FROM claims WHERE parent=?',(state['parent_key'],)).fetchone()
            if row is None:
                if not create or guard.exists():
                    raise ValueError('Missing durable registry claim')
                db.execute('INSERT INTO claims VALUES (?,?,?,0)',(state['parent_key'],*expected));db.commit();ready=False
            else:
                if row[:2]!=expected or row[2] not in (0,1):
                    raise ValueError('Parent already claimed or registry/source drift')
                ready=bool(row[2])
            if guard.exists():
                if read(guard)!=guard_value:raise ValueError('Registry guard differs')
            else:
                durable(guard,guard_value)
            if mark_ready:
                db.execute('UPDATE claims SET ready=1 WHERE parent=?',(state['parent_key'],));db.commit();ready=True
            elif not create and not ready:
                raise ValueError('Child initialization incomplete; resume init at same path')
            return ready
        finally:db.close()


def dispatch_fences(state,child,binding,event=None):
    """External write-ahead fence survives rollback/loss of the child alone."""
    registry_claim(state,child,binding,False)
    root=Path(state['policy']['registry_root']).resolve()
    with locked(root):
        db=sqlite3.connect(root/'registry.sqlite3')
        try:
            db.execute('PRAGMA synchronous=FULL')
            if event is not None:
                encoded=json.dumps(event,sort_keys=True)
                prior=db.execute('SELECT value FROM dispatch_fences WHERE parent=? AND attempt=?',(state['parent_key'],event['attempt_id'])).fetchone()
                if prior is not None:
                    raise ValueError('Dispatch attempt already fenced')
                db.execute('INSERT INTO dispatch_fences VALUES (?,?,?)',(state['parent_key'],event['attempt_id'],encoded));db.commit()
            return {attempt:json.loads(value) for attempt,value in db.execute('SELECT attempt,value FROM dispatch_fences WHERE parent=?',(state['parent_key'],))}
        finally:db.close()


def binding_for(config,state,resolution,child):
    return fingerprint([state['parent_digest'],state['policy_sha256'],state['parent_key'],config,
        resolution,digest(config['proof']) if config.get('proof') else None,canonical(child),identity(state['bundle'])])

def resolution_record(config,state,resolution):
    return dict(parent_digest=state['parent_digest'],parent_key=state['parent_key'],
        original_intent=state['unresolved'][0],resolution_status=resolution['status'],
        evidence_binding=resolution.get('evidence_binding'),
        proof_sha256=digest(config['proof']) if config.get('proof') else None,
        disposition='AUTHORIZED_ONE_SHOT_REPLACEMENT' if resolution['status']=='REPLACEMENT_AUTHORIZED' else ('FIRST_DISPATCH_IN_CHILD' if resolution['status']=='PRE_SEND_PROVEN' else 'COLLECT_EXISTING_CALL_ONLY'))


@managed
def initialize(config_path,child):
    child=Path(child).resolve();config,state,resolution=load_context(config_path)
    if contained(child,state['snapshot']) or contained(state['snapshot'],child):
        raise ValueError('Child overlaps parent')
    if resolution['status']=='BLOCKED_UNKNOWN':return forecast(state,resolution)
    for issuer in state['policy']['issuers'].values():
        if contained(issuer['key_path'],child):raise ValueError('Issuer key inside child')
    binding=binding_for(config,state,resolution,child)
    ready=registry_claim(state,child,binding,True)
    with locked(child):
        path=child/'manifest.json'
        if ready and not path.exists():
            raise ValueError('Initialized child manifest missing')
        manifest={'config':config,'config_sha256':digest(config_path),'binding':binding,'child':str(child)}
        if path.exists():
            if read(path)!=manifest:raise ValueError('Child identity drift')
        else:
            if any(p.name!='process.lock' for p in child.iterdir()):raise ValueError('Unrecognized child artifacts')
            durable(path,manifest)
        record_path=child/'resolution.json';record=resolution_record(config,state,resolution)
        if record_path.exists():
            if read(record_path)!=record:raise ValueError('Resolution ledger changed')
        elif ready:
            raise ValueError('Resolution ledger missing')
        else:
            durable(record_path,record)
        if ready and not (child/'continuation.sqlite3').exists():
            raise ValueError('Initialized child database missing')
        if not ready and any((child/'attempts').glob('*')):
            raise ValueError('Attempt exists before registered initialization')
        db=child_database(child)
        try:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if ready and not {'meta','attempts','aliases'}<=tables:
                raise ValueError('Initialized child schema missing')
            db.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY,logical TEXT UNIQUE NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt_sha TEXT,error TEXT,elapsed REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS aliases (logical TEXT PRIMARY KEY, source TEXT NOT NULL)')
            db.commit()
        finally:db.close()
        registry_claim(state,child,binding,False,mark_ready=True)
    return status(config_path,child)

def open_child(config_path,child):
    config,state,resolution=load_context(config_path);child=Path(child).resolve()
    manifest=read(child/'manifest.json');binding=binding_for(config,state,resolution,child)
    if manifest!={'config':config,'config_sha256':digest(config_path),'binding':binding,'child':str(child)}:
        raise ValueError('Child configuration/source/code drift')
    registry_claim(state,child,binding,False)
    if read(child/'resolution.json')!=resolution_record(config,state,resolution):
        raise ValueError('Resolution ledger drift')
    if not (child/'continuation.sqlite3').exists():raise ValueError('Child journal missing')
    db=child_database(child)
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'meta','attempts','aliases'}<=tables:db.close();raise ValueError('Child journal corrupted')
    rows=[dict(r) for r in db.execute('SELECT * FROM attempts ORDER BY rowid')]
    fences=dispatch_fences(state,child,binding)
    expected_fences={row['id']:{'attempt_id':row['id'],'logical_id':row['logical'],'reservation':json.loads(row['reservation'])} for row in rows}
    if fences!=expected_fences:
        raise ValueError('External dispatch fence differs: child rollback or incomplete intent; reconciliation required')
    if {p.name for p in (child/'attempts').glob('*') if p.is_dir()}!={r['id'] for r in rows}:
        db.close();raise ValueError('Child attempt orphan/missing')
    inherited=known_results(state)
    recovered_row=db.execute("SELECT value FROM meta WHERE key='recovered'").fetchone()
    recovery_path=child/'recovered_receipt.json'
    if recovery_path.exists() and recovered_row is None:
        # File-before-meta crash is reconciled by collect only; never ignored.
        raw=recovery_path.read_bytes()
        expected={resolution.get('local_receipt_sha256')}
        captured=state['manifest']['measurement']+'/attempts/'+state['unresolved'][0]['id']+'/raw_receipt.json'
        expected.add(state['manifest']['files'].get(captured))
        expected.discard(None)
        checksum=sha256(raw).hexdigest()
        if not expected or checksum not in expected:
            raise ValueError('Orphan recovered receipt lacks independent checksum; reconciliation required')
        from .contracts import no_duplicate_keys
        recovered=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
        validate_recovered(state,resolution,recovered)
        db.execute("INSERT INTO meta VALUES ('recovered',?)",(checksum,));db.commit()
        recovered_row=(checksum,)
    recovered=read(recovery_path) if recovered_row else None
    if recovered:
        if digest(child/'recovered_receipt.json')!=recovered_row[0]:raise ValueError('Recovered receipt changed')
        validate_recovered(state,resolution,recovered)
        inherited=known_results(state,recovered)
    result=dict(inherited)
    parent_attempts={r['id'] for r in state['rows']}
    child_attempts=set()
    used_calls={v['receipt']['call_id'] for v in inherited.values()}
    for row in rows:
        if len(row['id'])!=32 or any(c not in '0123456789abcdef' for c in row['id']) or row['id'] in parent_attempts or row['id'] in child_attempts:
            raise ValueError('Child/parent attempt ID collision')
        child_attempts.add(row['id'])
        arm=state['arms'].get(row['logical'])
        if arm is None or row['logical'] in inherited or row['state'] not in ('INTENT','UNKNOWN','SUCCESS'):
            raise ValueError('Invalid child attempt')
        directory=child/'attempts'/row['id'];reservation=costs(arm)
        from .replacement import intent as child_intent
        if json.loads(row['reservation'])!=reservation or read(directory/'intent.json')!=child_intent(state,resolution,row['logical'],row['id'],reservation):
            raise ValueError('Child intent mismatch')
        if row['state']=='SUCCESS':
            receipt=read(directory/'raw_receipt.json')
            if digest(directory/'raw_receipt.json')!=row['receipt_sha']:raise ValueError('Child receipt changed')
            validate_receipt(receipt,arm,row['logical'],row['id'],state['bundle'],directory)
            if receipt['call_id'] in used_calls:raise ValueError('Backend call ID reused across sources')
            used_calls.add(receipt['call_id'])
            result[row['logical']]={'receipt':receipt,'origin':'child','attempt_id':row['id']}
    for alias in db.execute('SELECT * FROM aliases'):
        target,source=alias['logical'],alias['source']
        if target in {r['logical'] for r in rows} or target in result or source not in result or target not in state['arms']:
            raise ValueError('Child alias invalid')
        if signature(state['arms'][target],state['bundle'])!=signature(state['arms'][source],state['bundle']):
            raise ValueError('Child alias lineage mismatch')
        result[target]={**result[source],'alias_of':source}
    late=child/'late_original.json'
    late_meta=db.execute("SELECT value FROM meta WHERE key='late_original_sha'").fetchone()
    if late.exists() or late_meta:
        if not late.exists() or not late_meta or digest(late)!=late_meta['value']:
            raise ValueError('Late original archive lost, orphaned or changed')
        if state['bundle']['mode']=='real':
            evidence=child/'late_original_evidence.json'
            evidence_meta=db.execute("SELECT value FROM meta WHERE key='late_original_evidence_sha'").fetchone()
            if not evidence.exists() or not evidence_meta or digest(evidence)!=evidence_meta['value']:
                raise ValueError('Late original provenance lost or changed')
            if read(evidence).get('receipt_sha256')!=digest(late):raise ValueError('Late receipt evidence checksum mismatch')
        value=read(late);original=state['unresolved'][0]
        validate_receipt(value,state['arms'][original['logical']],original['logical'],original['id'],state['bundle'])
        if value['call_id'] in {v['receipt']['call_id'] for v in result.values()}:
            raise ValueError('Late original call collides with selected result')
    return db,state,resolution,rows,result,recovered

def validate_recovered(state,resolution,receipt):
    if resolution['status']!='COLLECT_ONLY':raise ValueError('Collect proof required')
    row=state['unresolved'][0]
    if receipt.get('call_id')!=resolution['call_id']:raise ValueError('Recovered call binding mismatch')
    validate_receipt(receipt,state['arms'][row['logical']],row['logical'],row['id'],state['bundle'])

@managed
def status(config_path,child):
    child=Path(child).resolve()
    with locked(child):
        db,state,resolution,rows,result,recovered=open_child(config_path,child)
        try:
            unknown=[r for r in rows if r['state']!='SUCCESS']
            proposal=forecast(state,resolution,recovered)
            remaining=None
            if proposal['status']=='READY':
                consumed={key:sum(json.loads(r['reservation'])[key] for r in rows) for key in proposal['remaining_reservations']}
                remaining={key:proposal['remaining_reservations'][key]-consumed[key] for key in consumed}
                if any(value<0 for value in remaining.values()):raise ValueError('Child budget overrun')
            return dict(status='BLOCKED_UNKNOWN' if unknown else ('COMPLETE' if len(result)==153 else resolution['status']),
                parent_counts=state['counts'],child_intents=len(rows),child_success=sum(r['state']=='SUCCESS' for r in rows),
                child_unknown=len(unknown),merged_arms=len(result),initial_child_allowance=proposal,current_child_remaining=remaining,
                parent_original_intent_unchanged=True,
                parent_interrupted_intents=state['unresolved'],
                parent_original_reservations={key:sum(json.loads(r['reservation'])[key] for r in state['rows']) for key in ('requests','pairs','batches','tokens','attempts','retries')},
                child_reservations={key:sum(json.loads(r['reservation'])[key] for r in rows) for key in ('requests','pairs','batches','tokens','attempts','retries')},
                known_raw_tokens=sum(v['receipt']['input_tokens'] for v in {v['attempt_id']:v for v in result.values()}.values()),
                accounted_padded_tokens=sum(v['receipt'].get('padded_input_tokens',costs(state['arms'][key])['tokens']) for key,v in {v['attempt_id']:(key,v) for key,v in result.items()}.values()),
                unknown_usage=len(unknown)+(0 if recovered or resolution['status']=='PRE_SEND_PROVEN' or (child/'late_original.json').exists() else 1),
                late_original=read(child/'late_original.json') if (child/'late_original.json').exists() else None,
                selected_winner='replacement' if resolution['status']=='REPLACEMENT_AUTHORIZED' and rows else None,
                cost_usd='UNKNOWN')
        finally:db.close()

@managed
def collect(config_path,child,*,receipt_path=None,allow_real=False):
    child=Path(child).resolve()
    with locked(child):
        db,state,resolution,rows,result,recovered=open_child(config_path,child)
        try:
            pending=[r for r in rows if r['state'] in ('INTENT','UNKNOWN')]
            if pending:
                if len(pending)!=1:raise ValueError('Ambiguous child collection')
                item=pending[0];directory=child/'attempts'/item['id'];path=directory/'raw_receipt.json'
                event=uuid.uuid4().hex;started=time.perf_counter()
                durable(directory/(event+'-collect-start.json'),{'new_submission':False})
                try:
                    if path.exists():value=read(path)
                    elif state['bundle']['mode']=='real' and allow_real:
                        value=RealTransport().collect(state['arms'][item['logical']],item['logical'],item['id'],directory,state['bundle']['scorer'])
                    else:raise ValueError('No saved child receipt; outcome remains unknown')
                    validate_receipt(value,state['arms'][item['logical']],item['logical'],item['id'],state['bundle'],directory)
                    db.execute("UPDATE attempts SET state='SUCCESS',receipt_sha=?,error=NULL WHERE id=?",(digest(path),item['id']));db.commit()
                    durable(directory/(event+'-collect-end.json'),{'status':'SUCCESS','elapsed':time.perf_counter()-started,'new_submission':False})
                except Exception as error:
                    durable(directory/(event+'-collect-end.json'),{'status':'BLOCKED_UNKNOWN','elapsed':time.perf_counter()-started,'error':type(error).__name__,'usage':'UNKNOWN','new_submission':False})
                    raise
                return {'status':'CHILD_RECEIPT_COLLECTED','new_submissions':0}
            if recovered:return {'status':'ALREADY_COLLECTED','new_submissions':0}
            if resolution['status']!='COLLECT_ONLY':raise ValueError('No verified collect authorization')
            row=state['unresolved'][0];directory=child/'collection'/row['id'];directory.mkdir(parents=True,exist_ok=True)
            call=resolution['call_id'];started=time.perf_counter();event=uuid.uuid4().hex
            durable(directory/(event+'-start.json'),{'call_id':call,'new_submission':False})
            try:
                if receipt_path:
                    local=Path(receipt_path).resolve();raw=local.read_bytes()
                    expected=[]
                    if resolution.get('local_receipt_sha256'):expected.append(resolution['local_receipt_sha256'])
                    if contained(local,state['snapshot']):
                        expected.append(state['manifest']['files'].get(local.relative_to(Path(state['snapshot'])).as_posix()))
                    if not expected or any(sha256(raw).hexdigest()!=value for value in expected):
                        raise ValueError('Local receipt has no matching independent signed or captured checksum')
                    from .contracts import no_duplicate_keys
                    receipt=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
                else:
                    if state['bundle']['mode']!='real' or not allow_real:raise ValueError('No local receipt or explicit real collection')
                    submission=directory/'submission.json'
                    if not submission.exists():durable(submission,{'logical_id':row['logical'],'attempt_id':row['id'],'call_id':call})
                    receipt=RealTransport().collect(state['arms'][row['logical']],row['logical'],row['id'],directory,state['bundle']['scorer'])
                validate_recovered(state,resolution,receipt)
                target=child/'recovered_receipt.json'
                if target.exists() and read(target)!=receipt:raise ValueError('Recovered receipt conflict')
                if not target.exists():
                    if receipt_path:
                        # Preserve the authenticated export bytes across file-before-meta crashes.
                        with target.open('xb') as stream:
                            stream.write(raw);stream.flush();os.fsync(stream.fileno())
                    else:
                        durable(target,receipt)
                db.execute("INSERT OR REPLACE INTO meta VALUES ('recovered',?)",(digest(target),));db.commit()
                durable(directory/(event+'-end.json'),{'status':'SUCCESS','elapsed':time.perf_counter()-started,'new_submission':False})
            except Exception as error:
                durable(directory/(event+'-end.json'),{'status':'BLOCKED_UNKNOWN','error':type(error).__name__,'elapsed':time.perf_counter()-started,'usage':'UNKNOWN','new_submission':False})
                raise
        finally:db.close()
    return status(config_path,child)

@managed
def execute(config_path,child,*,allow_real=False,transport=None):
    child=Path(child).resolve()
    with locked(child):
        db,state,resolution,rows,result,recovered=open_child(config_path,child)
        try:
            plan=forecast(state,resolution,recovered)
            if plan['status']!='READY' or any(r['state']!='SUCCESS' for r in rows):
                raise ValueError('BLOCKED_UNKNOWN: unresolved outcome')
            if state['bundle']['mode']=='real':
                if not allow_real:raise ValueError('Explicit real authorization required')
                validate(state['bundle'],real=True)
            totals={k:sum(json.loads(r['reservation'])[k] for r in rows) for k in plan['remaining_reservations']}
            if any(totals[k]>plan['remaining_reservations'][k] for k in totals):
                raise ValueError('Existing child reservations exceed linked allowance')
            ordered=list(state['bundle']['arms'])
            if resolution['status']=='REPLACEMENT_AUTHORIZED':
                original=state['unresolved'][0]['logical']
                ordered.sort(key=lambda arm: logical_id(arm,state['bundle']['scorer'])!=original)
            for arm in ordered:
                logical=logical_id(arm,state['bundle']['scorer'])
                if logical in result:continue
                source=next((key for key in result if signature(state['arms'][key],state['bundle'])==signature(arm,state['bundle'])),None)
                if source and not (resolution['status']=='REPLACEMENT_AUTHORIZED' and logical==state['unresolved'][0]['logical']):
                    db.execute('INSERT INTO aliases VALUES (?,?)',(logical,source));db.commit()
                    result[logical]={**result[source],'alias_of':source};continue
                reservation=costs(arm)
                if any(totals[k]+reservation[k]>plan['remaining_reservations'][k] for k in totals):
                    raise ValueError('Remaining-only budget exceeded')
                if resolution['status']=='REPLACEMENT_AUTHORIZED':
                    _,fresh_state,fresh_resolution=load_context(config_path)
                    if fresh_resolution!=resolution or fresh_state['parent_digest']!=state['parent_digest']:
                        raise ValueError('Replacement reconciliation changed before dispatch')
                attempt=uuid.uuid4().hex
                if attempt in {r['id'] for r in state['rows']} or attempt in {r['id'] for r in rows}:
                    raise ValueError('Child attempt ID collides with existing history')
                dispatch_fences(state,child,binding_for(read(config_path),state,resolution,child),
                    {'attempt_id':attempt,'logical_id':logical,'reservation':reservation})
                directory=child/'attempts'/attempt;directory.mkdir(parents=True)
                from .replacement import intent as child_intent
                durable(directory/'intent.json',child_intent(state,resolution,logical,attempt,reservation))
                db.execute('INSERT INTO attempts VALUES (?,?,?,?,NULL,NULL,NULL)',(attempt,logical,'INTENT',json.dumps(reservation)));db.commit()
                started=time.perf_counter()
                try:
                    client=transport or (MockTransport(state['bundle'].get('mock_plan',{})) if state['bundle']['mode']=='mock' else RealTransport())
                    if not isinstance(client,MockTransport if state['bundle']['mode']=='mock' else RealTransport):raise ValueError('Transport mode mismatch')
                    receipt=client.submit(arm,logical,attempt,directory,state['bundle']['scorer'])
                    if read(directory/'raw_receipt.json')!=receipt:raise ValueError('Durable receipt differs')
                    validate_receipt(receipt,arm,logical,attempt,state['bundle'],directory)
                    if any(v['receipt']['call_id']==receipt['call_id'] for v in result.values()):
                        raise ValueError('Backend call ID reused across sources')
                    db.execute("UPDATE attempts SET state='SUCCESS',receipt_sha=? WHERE id=?",(digest(directory/'raw_receipt.json'),attempt));db.commit()
                    result[logical]={'receipt':receipt,'origin':'child','attempt_id':attempt}
                except Exception as error:
                    db.execute("UPDATE attempts SET state='UNKNOWN',error=? WHERE id=?",(type(error).__name__,attempt));db.commit();raise
                finally:
                    db.execute('UPDATE attempts SET elapsed=? WHERE id=?',(time.perf_counter()-started,attempt));db.commit()
                for key in totals:totals[key]+=reservation[key]
        finally:db.close()
    return status(config_path,child)

@managed
def evaluate(config_path,child,gold_path):
    child=Path(child).resolve()
    with locked(child):
        db,state,resolution,rows,result,recovered=open_child(config_path,child)
        try:
            if len(result)!=153 or any(r['state']!='SUCCESS' for r in rows):
                raise ValueError('Merged results incomplete; gold access forbidden')
            binding=fingerprint({k:{'receipt':v['receipt'],'origin':v['origin'],'attempt_id':v['attempt_id']} for k,v in result.items()})
            lock=child/'results_lock.json'
            if not lock.exists():durable(lock,{'binding':binding,'parent_digest':state['parent_digest']})
            elif read(lock)!={'binding':binding,'parent_digest':state['parent_digest']}:raise ValueError('Results lock mismatch')
            receipts={k:v['receipt'] for k,v in result.items()}
        finally:db.close()
    from .evaluation import evaluate_complete_receipts
    return evaluate_complete_receipts(state['bundle'],receipts,binding,status(config_path,child),gold_path)


@managed
def collect_late_original(config_path,child,receipt_path,*,evidence_path=None):
    """Archive a late original separately; never promote it to selected results."""
    child=Path(child).resolve()
    with locked(child):
        db,state,resolution,rows,result,_=open_child(config_path,child)
        try:
            if resolution['status']!='REPLACEMENT_AUTHORIZED' or not rows:
                raise ValueError('No replacement dispatch; use ordinary recovery')
            original=state['unresolved'][0];arm=state['arms'][original['logical']]
            raw=Path(receipt_path).read_bytes()
            from .contracts import no_duplicate_keys
            receipt=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
            if state['bundle']['mode']=='real':
                if evidence_path is None:raise ValueError('Real late original requires AG attestation')
                evidence_raw=Path(evidence_path).read_bytes()
                packet=json.loads(evidence_raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
                expected={'schema':'CM4_LATE_ORIGINAL_REAL_V1','parent_digest':state['parent_digest'],
                    'attempt_id':original['id'],'logical_id':original['logical'],
                    'request_id':request_id(arm,state['bundle']['scorer']),
                    'call_id':receipt.get('call_id'),'receipt_sha256':sha256(raw).hexdigest(),
                    'source':'AG_VERIFIED_BACKEND_EXPORT','evidence_refs':packet.get('evidence_refs')}
                refs=packet.get('evidence_refs')
                if packet!=expected or not isinstance(refs,dict) or not refs:
                    raise ValueError('Late original attestation mismatch')
                for name,checksum in refs.items():
                    if digest(name)!=checksum:raise ValueError('Late original provenance changed')
            validate_receipt(receipt,arm,original['logical'],original['id'],state['bundle'])
            if receipt['call_id'] in {v['receipt']['call_id'] for v in result.values()}:
                raise ValueError('Late original collides with selected receipt')
            if state['bundle']['mode']=='real':
                evidence=child/'late_original_evidence.json'
                if evidence.exists():
                    if evidence.read_bytes()!=evidence_raw:raise ValueError('Late provenance changed')
                else:
                    with evidence.open('xb') as stream:stream.write(evidence_raw);stream.flush();os.fsync(stream.fileno())
                db.execute("INSERT OR REPLACE INTO meta VALUES ('late_original_evidence_sha',?)",(digest(evidence),));db.commit()
            path=child/'late_original.json'
            if path.exists():
                if path.read_bytes()!=raw:raise ValueError('Conflicting late original')
            else:
                with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            db.execute("INSERT OR REPLACE INTO meta VALUES ('late_original_sha',?)",(digest(path),));db.commit()
            return {'status':'LATE_ORIGINAL_ARCHIVED','selected_winner':'replacement',
                    'original_attempt':original['id'],'call_id':receipt['call_id'],
                    'raw_tokens':receipt['input_tokens'],'cost_usd':receipt.get('cost_usd','UNKNOWN'),
                    'sha256':digest(path),'new_submissions':0}
        finally:db.close()
