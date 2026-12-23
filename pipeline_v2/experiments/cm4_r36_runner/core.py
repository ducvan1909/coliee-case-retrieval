"""Durable fixture-only coordination. Never executes network or creates a campaign."""
import contextlib,hashlib,json,math,sqlite3,tempfile
from pathlib import Path

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'))
def binding(value):return hashlib.sha256(canonical(value).encode()).hexdigest()
CATALOG_SHA256='f63e3c56b7b5d3f23da47579f25e6d662b4fa21e1b6c6f2b2445801485451623'
def approved_sessions():
 raw=Path(__file__).with_name('approved.json').read_bytes()
 if hashlib.sha256(raw).hexdigest()!=CATALOG_SHA256:raise ValueError('Approved scope catalog changed')
 return json.loads(raw)
def session_key(session):return binding(session)
def validate_sessions(sessions):
 expected=approved_sessions()
 if len(sessions)!=6 or {canonical(s) for s in sessions}!={canonical(s) for s in expected}:raise ValueError('Exactly six approved bound sessions required')
 if len({session_key(s) for s in sessions})!=6:raise ValueError('Duplicate session')
 return {session_key(s):s for s in sessions}

class Registry:
 def __init__(self,root):
  self.root=Path(root);self.path=self.root/'registry.sqlite3';self.marker=self.root/'REGISTRY_IDENTITY.json'
  if not self.path.is_file() or not self.marker.is_file():raise ValueError('Registry missing; recreation or fresh reset forbidden')
  marker=json.loads(self.marker.read_text(encoding='utf8'));self.identity=marker['identity']
  with self.connection() as db:
   value=db.execute('SELECT value FROM metadata WHERE key=?',('identity',)).fetchone()
   if value is None or value[0]!=self.identity:raise ValueError('Registry identity differs')
   stored=list(db.execute('SELECT id,descriptor FROM sessions'))
   if any(r['id']!=session_key(json.loads(r['descriptor'])) for r in stored):raise ValueError('Session primary key differs')
   sessions=[json.loads(r['descriptor']) for r in stored]
   if binding(validate_sessions(sessions))!=self.identity:raise ValueError('Registry bound session set differs')
 @classmethod
 def create(cls,root,sessions):
  mapped=validate_sessions(sessions);root=Path(root).resolve()
  if not root.is_relative_to(Path(tempfile.gettempdir()).resolve()):raise ValueError('Only isolated OS-temp fixture registry may be created')
  root.mkdir(parents=True,exist_ok=False);identity=binding(mapped);db=sqlite3.connect(root/'registry.sqlite3')
  try:
   db.executescript('CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE sessions(id TEXT PRIMARY KEY,descriptor TEXT NOT NULL,state TEXT NOT NULL,head TEXT); CREATE TABLE attempts(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,native_id TEXT NOT NULL,payload_binding TEXT NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt TEXT,native_head TEXT,UNIQUE(session_id,native_id)); CREATE TABLE snapshot_proofs(session_id TEXT PRIMARY KEY,value TEXT NOT NULL);')
   db.execute('INSERT INTO metadata VALUES (?,?)',('identity',identity))
   db.executemany('INSERT INTO sessions VALUES (?,?,?,?)',[(sid,canonical(s),'ACTIVE',None) for sid,s in mapped.items()]);db.commit()
  finally:db.close()
  (root/'REGISTRY_IDENTITY.json').write_text(canonical({'identity':identity})+'\n',encoding='utf8',newline='\n');return cls(root)
 @contextlib.contextmanager
 def connection(self):
  if not self.path.is_file() or not self.marker.is_file():raise ValueError('Registry lost; no recreation')
  if json.loads(self.marker.read_text(encoding='utf8'))['identity']!=self.identity:raise ValueError('Registry marker identity changed')
  db=sqlite3.connect(self.path.resolve().as_uri()+'?mode=rw',uri=True,timeout=10);db.row_factory=sqlite3.Row
  try:
   found=db.execute('SELECT value FROM metadata WHERE key=?',('identity',)).fetchone()
   if found is None or found[0]!=self.identity:raise ValueError('Registry identity changed')
   rows=list(db.execute('SELECT id,descriptor FROM sessions'))
   if any(r['id']!=session_key(json.loads(r['descriptor'])) for r in rows) or binding(validate_sessions([json.loads(r['descriptor']) for r in rows]))!=self.identity:raise ValueError('Registry session catalog changed')
   yield db
  finally:db.close()
 def _snapshot_view(self,db,session_id):
  row=db.execute('SELECT id,descriptor,state,head FROM sessions WHERE id=?',(session_id,)).fetchone()
  if row is None:raise ValueError('Snapshot session outside approved scope')
  return dict(identity=self.identity,session=dict(row),attempts=[dict(r) for r in db.execute('SELECT * FROM attempts WHERE session_id=? ORDER BY id',(session_id,))],stop=self.stopped())
 def snapshot_view(self,session_id):
  with self.connection() as db:return self._snapshot_view(db,session_id)
 def snapshot_proof(self,session_id):
  with self.connection() as db:
   if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='snapshot_proofs'").fetchone():return None
   row=db.execute('SELECT value FROM snapshot_proofs WHERE session_id=?',(session_id,)).fetchone()
   return json.loads(row[0]) if row else None
 def record_snapshot_proof(self,session_id,proof,expected_registry_fingerprint):
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE')
   if binding(self._snapshot_view(db,session_id))!=expected_registry_fingerprint:raise ValueError('Registry changed while publishing snapshot')
   db.execute('INSERT INTO snapshot_proofs(session_id,value) VALUES (?,?) ON CONFLICT(session_id) DO UPDATE SET value=excluded.value',(session_id,canonical(proof)));db.commit()
 def bind_initial_head(self,session_id,head):
  if not isinstance(head,str) or not head:raise ValueError('Initial native head required')
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT state,head FROM sessions WHERE id=?',(session_id,)).fetchone()
   if row is None or row['state']!='ACTIVE' or db.execute('SELECT 1 FROM attempts WHERE session_id=?',(session_id,)).fetchone():raise ValueError('Initial binding only before attempts')
   if row['head'] not in (None,head):raise ValueError('Initial head cannot reset state')
   db.execute('UPDATE sessions SET head=? WHERE id=?',(head,session_id));db.commit()
 def stopped(self):return (self.root/'STOP').exists()
 def reserve(self,session_id,native_id,payload_binding,*,search_query_id,prior_head=None,input_tokens=None,output_tokens=None):
  if self.stopped():raise ValueError('STOP set; no new request')
  if type(input_tokens) is not int or not 0<=input_tokens<=8500 or type(output_tokens) is not int or not 0<=output_tokens<=1024:raise ValueError('Known native reservation within existing caps required')
  if not all(isinstance(v,str) and v for v in (native_id,payload_binding)):raise ValueError('Native request and payload binding required')
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE')
   row=db.execute('SELECT * FROM sessions WHERE id=?',(session_id,)).fetchone()
   if row is None or row['state']!='ACTIVE':raise ValueError('Session outside approved scope or terminal')
   descriptor=json.loads(row['descriptor'])
   if search_query_id!=descriptor['scope']['search_query_id']:raise ValueError('Next search query fence')
   if row['head'] is not None and row['head']!=prior_head:raise ValueError('Native ledger head differs')
   if db.execute("SELECT 1 FROM attempts WHERE state!='COMMITTED'").fetchone():raise ValueError('Unresolved attempt blocks all dispatch')
   aid=binding([session_id,native_id])
   reservation=dict(input_tokens=input_tokens,output_tokens=output_tokens,max_payload_tokens=8500,max_output_tokens=1024,cumulative_limits='INHERITED_NATIVE_UNLIMITED_NOT_ZERO',no_retry=True)
   db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?)',(aid,session_id,native_id,payload_binding,'INTENT',canonical(reservation),None,None));db.commit();return aid
 def sending(self,attempt_id):
  if self.stopped():raise ValueError('STOP set; reserved request not dispatched')
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT state FROM attempts WHERE id=?',(attempt_id,)).fetchone()
   if row is None or row['state']!='INTENT':raise ValueError('Attempt not dispatchable')
   db.execute('UPDATE attempts SET state=? WHERE id=?',('SENDING',attempt_id));db.commit()
 def unknown(self,attempt_id,reason,raw_receipt=None):
  with self.connection() as db:
   row=db.execute("SELECT receipt FROM attempts WHERE id=? AND state!='COMMITTED'",(attempt_id,)).fetchone()
   if row is None:raise ValueError('Unknown or committed attempt cannot become uncertain')
   receipt=json.loads(row['receipt']) if row['receipt'] else {}
   if raw_receipt is not None:
    if not isinstance(raw_receipt,dict):raise ValueError('Raw uncertain receipt must be an object')
    if receipt:receipt.setdefault('_additional_unattributed_raw_receipts',[]).append(raw_receipt)
    else:receipt=dict(raw_receipt,_registry_validated=False)
   receipt['_outcome_uncertain_reason']=reason
   db.execute("UPDATE attempts SET state='UNKNOWN',receipt=? WHERE id=?",(canonical(receipt),attempt_id));db.commit()
 def receive(self,attempt_id,receipt):
  # Incurrence is persisted even if receipt validation fails. No resend is allowed.
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT * FROM attempts WHERE id=?',(attempt_id,)).fetchone()
   if row is None or row['state']!='SENDING':raise ValueError('Unexpected or duplicate receipt')
   valid=receipt.get('attempt_id')==attempt_id and receipt.get('session_id')==row['session_id'] and receipt.get('native_request_id')==row['native_id'] and receipt.get('payload_binding')==row['payload_binding']
   valid=valid and receipt.get('status')=='success' and receipt.get('received_response') is True and receipt.get('unknown') is False
   valid=valid and all(type(receipt.get(k)) is int and receipt[k]>=0 for k in ('input_tokens','output_tokens'))
   reserved=json.loads(row['reservation'])
   valid=valid and receipt.get('input_tokens',0)<=reserved['input_tokens'] and receipt.get('output_tokens',0)<=reserved['output_tokens']
   receipt=dict(receipt,_registry_validated=bool(valid))
   db.execute('UPDATE attempts SET state=?,receipt=? WHERE id=?',('RECEIVED' if valid else 'UNKNOWN',canonical(receipt),attempt_id));db.commit()
   if not valid:raise ValueError('Invalid receipt/binding/outcome/reserved usage; outcome UNKNOWN')

 def commit(self,attempt_id,native_head):
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT * FROM attempts WHERE id=?',(attempt_id,)).fetchone()
   if row is None or row['state']!='RECEIVED':raise ValueError('No validated durable receipt')
   if not native_head:raise ValueError('Native commit head required')
   db.execute("UPDATE attempts SET state='COMMITTED',native_head=? WHERE id=?",(native_head,attempt_id));db.execute('UPDATE sessions SET head=? WHERE id=?',(native_head,row['session_id']));db.commit()
 def recover(self):
  with self.connection() as db:
   db.execute("UPDATE attempts SET state='UNKNOWN' WHERE state IN ('INTENT','SENDING')");db.commit()
  return self.status()
 def finish(self,session_id,search_query_id,terminal_proof=None):
  with self.connection() as db:
   db.execute('BEGIN IMMEDIATE')
   row=db.execute('SELECT descriptor,head FROM sessions WHERE id=?',(session_id,)).fetchone()
   if row is None or json.loads(row[0])['scope']['search_query_id']!=search_query_id:raise ValueError('Completion scope differs')
   proof=terminal_proof or {}
   if proof.get('session_id')!=session_id or proof.get('search_query_id')!=search_query_id or proof.get('native_head')!=row['head'] or not row['head'] or proof.get('query_concluded') is not True or proof.get('next_search_admitted') is not False or proof.get('native_pending') is not False:raise ValueError('Native terminal proof missing')
   if db.execute("SELECT 1 FROM attempts WHERE session_id=? AND state!='COMMITTED'",(session_id,)).fetchone():raise ValueError('Unresolved session cannot complete')
   db.execute("UPDATE sessions SET state='COMPLETE' WHERE id=?",(session_id,));db.commit()
 def status(self):
  with self.connection() as db:
   return dict(identity=self.identity,sessions=[dict(r) for r in db.execute('SELECT id,state,head FROM sessions ORDER BY id')],attempts=[dict(r) for r in db.execute('SELECT * FROM attempts ORDER BY rowid')],stop=self.stopped())

def finite_nonnegative(value):
    try:return type(value) in (int,float) and value>=0 and math.isfinite(value)
    except OverflowError:return False

def accounting(registry):
    sessions=approved_sessions();maximal={}
    for session in sessions:
        key=(session['scope']['run_id'],session['scope']['query_case_id'],session['source_sha256'])
        if key not in maximal or session['prefix_last_seq']>maximal[key]['prefix_last_seq']:maximal[key]=session
    fields=('requests','retries','charged_input_tokens','charged_output_tokens')
    inherited={field:sum(s['inherited_usage'][field] for s in maximal.values()) for field in fields}
    receipts=[]
    for attempt in registry.status()['attempts']:
        if attempt['receipt']:receipts.append((attempt,json.loads(attempt['receipt'])))
    usage={}
    for field in ('input_tokens','output_tokens','cost_usd'):
        validated=[r for _,r in receipts if r.get('_registry_validated') is True]
        known=[r[field] for r in validated if finite_nonnegative(r.get(field))]
        usage[field]=dict(known_subtotal=sum(known),unknown_receipts=len(receipts)-len(known))
    return dict(inherited_deduplicated=inherited,inherited_scope='Maximal verified original prefixes per ledger; SQ3 subset of SQ8 and variants counted once',per_session_inherited={session_key(s):s['inherited_usage'] for s in sessions},new_attempts=len(registry.status()['attempts']),new_usage=usage,new_unknown_attempts=sum(a['state']=='UNKNOWN' for a in registry.status()['attempts']),new_in_flight_attempts=sum(a['state'] in ('INTENT','SENDING','RECEIVED') for a in registry.status()['attempts']),new_retries=0,historical_scope_count=len(maximal),invalid_cost_receipts=[dict(attempt_id=a['id'],raw_cost_usd=repr(r['cost_usd'])) for a,r in receipts if r.get('cost_usd') is not None and not finite_nonnegative(r['cost_usd'])],unattributed_invalid_receipts=[dict(attempt_id=a['id'],raw_receipt=r) for a,r in receipts if r.get('_registry_validated') is not True],outstanding_reservations=[dict(attempt_id=a['id'],state=a['state'],reservation=json.loads(a['reservation'])) for a in registry.status()['attempts'] if a['state']!='COMMITTED'])


def report_path(path):
 value=Path(path).resolve();allowed=(Path(tempfile.gettempdir()).resolve(),Path(__file__).resolve().parents[3]/'pipeline_v2/reviews/cm4_r36b_2_runner')
 if not any(value.is_relative_to(root) for root in allowed):raise ValueError('Fixture report must stay in OS temp or the new R3.6b review directory')
 return value
