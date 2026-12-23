"""Eight native lifecycle faults on four NEW fixture roots; explicit launch only.
Creation/syntax review does not run this harness. Never reuse an UNKNOWN root.
Public CLI only for lifecycle changes; SQLite/journals inspected read-only.
"""
import argparse,datetime,hashlib,json,os,sqlite3,subprocess,sys,tempfile,time,uuid
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key,accounting,Registry
from pipeline_v2.experiments.cm4_r36_runner.crash_probe import http_count,native_counts
KNOWN={'after_send','after_receipt','after_native_commit','after_registry_commit'}
SCHEDULE=(('root1',((723,'BASELINE','after_send'),(723,'CONTEXT','after_receipt'),(385,'BASELINE','after_intent'))),('root2',((385,'BASELINE','after_native_commit'),(385,'CONTEXT','after_registry_commit'),(957,'BASELINE','after_admission'))),('root3',((957,'BASELINE','before_http'),)),('root4',((957,'CONTEXT','timeout'),)))
BEFORE_STATE={'after_intent':'INTENT','after_admission':'INTENT','before_http':'SENDING','timeout':'UNKNOWN','after_send':'SENDING','after_receipt':'RECEIVED','after_native_commit':'RECEIVED','after_registry_commit':'COMMITTED'}
HISTORICAL=dict(requests=421,retries=3,charged_input_tokens=1787459,charged_output_tokens=45129)
class ProofUnknown(ValueError):pass
def require(ok,message):
 if not ok:raise ValueError(message)
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def state_by_id(state):return {r['id']:r for r in state['attempts']}
def prefix_proof(directory,desc):
 original=(directory/'prefix.jsonl').read_bytes();require(hashlib.sha256(original).hexdigest()==desc['prefix_sha256'],'Original prefix bytes changed');events=[json.loads(line) for line in original.splitlines() if line.strip()]
 require(len(events)==desc['prefix_last_seq'] and events[-1]['seq']==desc['prefix_last_seq'],'Prefix sequence differs')
 database=directory/'native/events.sqlite3';db=sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)
 try:actual=[dict(seq=n,**json.loads(body)) for n,body in db.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq',(desc['prefix_last_seq'],))]
 finally:db.close()
 require(actual==events,'Native SQL historical prefix differs');plan=life.read(directory/'PLAN.json');require(plan['settings']['budget']==desc['native_budget'],'Historical budget/caps differ')
 return dict(prefix_sha256=desc['prefix_sha256'],prefix_events=len(events),sqlite_prefix_equal=True,native_budget=desc['native_budget'],inherited_usage=desc['inherited_usage'])
def counts_delta(before,after):return {key:after[key]-value for key,value in before.items()}
def count_expect(before,after,events,results,actions,errors=0):
 expected=dict(events=events,request_results=results,action_started=actions,action_results=actions,action_errors=errors);require(counts_delta(before,after)==expected,'Native event/count delta differs: '+str(counts_delta(before,after))+' expected '+str(expected))
def accounting_proof(reg):
 value=accounting(reg);require(value['inherited_deduplicated']==HISTORICAL,'Historical deduplicated accounting differs');return value

def rejection_snapshot(root,reg,descriptors):
 """Read-only invariant proof across every session, including outstanding usage."""
 sessions={}
 for desc in descriptors:
  sid=session_key(desc);directory=root/'sessions'/sid
  sessions[sid]=dict(http_count=http_count(directory),native_counts=native_counts(directory),native_db_sha256=digest(directory/'native/events.sqlite3'))
 return dict(registry=reg.status(),accounting=accounting_proof(reg),sessions=sessions)

def run(args):
 sys.addaudithook(life.deny_network);out=args.output.resolve();require(not out.exists(),'New output directory required');out.mkdir(parents=True)
 frozen=life.read(args.freeze);require(life.code_pins()==frozen['code'],'Final code pins differ');descriptors=approved_sessions();worker_sha=frozen['code']['native_worker.py'];started=time.perf_counter()
 matrix=dict(profile='R36B2_EIGHT_NATIVE_FAULTS_FOUR_FRESH_ROOTS',status='STARTED',parent_pid=os.getpid(),freeze=str(args.freeze.resolve()),code_pins=frozen['code'],worker_sha256=worker_sha,groups=[],cases=[],commands=[],operational_ready=False,network_denied=True,new_provider_requests=0,new_retrieval_calls=0,limitations=['Hard-exit commands may not emit final executed-worker digest; record launch binding and preflight/reconcile digest separately, never invent it.','Timeout retains children and reservations; no automatic kill/retry/resend.','This harness has no real inference/retrieval path.','Historical native error counters are compared by delta, never required to be zero.'])
 def save():matrix['wall_seconds']=time.perf_counter()-started;life.write(out/'NATIVE_FAULT_MATRIX.json',matrix)
 def call(root,command,*extra,group,case=None):
  require(life.code_pins()==frozen['code'],'Code changed; no dispatch');index=len(matrix['commands']);stdout_path=out/f'{index:03d}-{command}.stdout.json';stderr_path=out/f'{index:03d}-{command}.stderr.txt';entry=dict(index=index,root=str(root),group=group,case=case,command=command,args=list(extra),status='STARTING',stdout=stdout_path.name,stderr=stderr_path.name,start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());matrix['commands'].append(entry);save()
  argv=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',command,'--root',str(root),*extra];wall=time.perf_counter();cpu=time.process_time();deadline=3900 if command in ('preflight','resume','status') else 1500
  with stdout_path.open('w',encoding='utf8') as stdout,stderr_path.open('w',encoding='utf8') as stderr:
   child=subprocess.Popen(argv,cwd=REPO,stdout=stdout,stderr=stderr);entry.update(pid=child.pid,status='RUNNING',deadline_seconds=deadline);save()
   try:child.wait(timeout=deadline)
   except subprocess.TimeoutExpired:
    entry.update(status='UNKNOWN',error='Parent deadline exceeded; late child retained; root quarantined; no resend',wall_seconds=time.perf_counter()-wall,harness_process_cpu_seconds=time.process_time()-cpu,child_retained=True);save();raise TimeoutError(entry['error'])
  try:value=life.read(stdout_path)
  except Exception as exc:value=dict(status='NO_JSON',read_error=type(exc).__name__+': '+str(exc))
  entry.update(status=value.get('status','UNKNOWN'),exit_code=child.returncode,wall_seconds=time.perf_counter()-wall,harness_process_cpu_seconds=time.process_time()-cpu,controller_cli_cpu_seconds=value.get('controller_cli_cpu_seconds'),command_cpu_seconds=value.get('command_cpu_seconds'),idle_memory_after_main_gc=value.get('idle_memory_after_main_gc'),executed_worker_sha256_when_reported=value.get('executed_worker_sha256'));save()
  if value.get('executed_worker_sha256') is not None:require(value['executed_worker_sha256']==worker_sha,'Reported worker digest differs')
  return child.returncode,value
 def good(root,command,*extra,group,case=None,expected):
  code,value=call(root,command,*extra,group=group,case=case);require(code==0 and value.get('status')==expected,'Unexpected public CLI result '+command+': '+str(value.get('status')));return value
 save()
 try:
  for group_name,cases in SCHEDULE:
   root=Path(tempfile.gettempdir())/('r36b1-f2-'+uuid.uuid4().hex[:8]);life.safe_root(root);require(not root.exists(),'Fresh root required');group=dict(name=group_name,root=str(root),status='PREPARING',cases=[],retained=True);matrix['groups'].append(group);save() # checkpoint before any prepare
   good(root,'prepare','--assets-root',str(args.assets_root),group=group_name,expected='PREPARED_FIXTURE');good(root,'preflight',group=group_name,expected='PREFLIGHT_PASS');good(root,'verify',group=group_name,expected='VERIFIED_FIXTURE');good(root,'seal',group=group_name,expected='SEALED_FIXTURE_ONLY')
   checked,manifest,reg=life.package(root);require(manifest['code']==frozen['code'],'Fixture code differs');require(not reg.status()['attempts'] and not reg.stopped(),'New fault root already active/stopped');accounting_proof(reg)
   preflight_digests=[]
   for desc in descriptors:
    init=life.read(root/('init-'+session_key(desc)+'.json'));require(init.get('status')=='PASS' and init.get('executed_worker_sha256')==worker_sha,'Final-worker preflight proof missing');preflight_digests.append(dict(session_id=session_key(desc),executed_worker_sha256=init['executed_worker_sha256']))
   group.update(status='RUNNING',preflight_worker_proofs=preflight_digests);save()
   for prefix,variant,phase in cases:
    require(not group.get('quarantined'),'Never execute on quarantined root');desc=next(d for d in descriptors if d['prefix_last_seq']==prefix and d['variant']==variant);sid=session_key(desc);directory=root/'sessions'/sid;case_id=group_name+'-'+phase;command_id='fault-'+phase+'-'+sid[:12];before=reg.status();prior=state_by_id(before);require(all(a['state']=='COMMITTED' for a in prior.values()),'Prior outcome unresolved')
    row=dict(case_id=case_id,group=group_name,phase=phase,session_id=sid,scope=desc['scope'],variant=variant,prefix_last_seq=prefix,command_id=command_id,status='STARTED',prefix_proof=prefix_proof(directory,desc),http_before=http_count(directory),native_before=native_counts(directory),registry_before=before,accounting_before=accounting_proof(reg));matrix['cases'].append(row);group['cases'].append(case_id);save()
    code,value=call(root,'execute','--session',sid,'--worker','warm','--command-id',command_id,'--fault',phase,group=group_name,case=case_id);row.update(fault_exit_code=code,fault_status=value.get('status'),registry_after_fault=reg.status(),native_after_fault=native_counts(directory),http_after_fault=http_count(directory));save()
    require(code!=0 and value.get('status')=='UNKNOWN','Expected injected fault UNKNOWN, not an ordinary successful execute');after=state_by_id(row['registry_after_fault']);new=[a for ident,a in after.items() if ident not in prior];require(len(new)==1 and len(after)==len(prior)+1,'Fault must add exactly one attempt')
    require(all(after[ident]==old for ident,old in prior.items()),'Prior committed attempts changed');attempt=new[0];row['attempt_id']=attempt['id'];require(attempt['session_id']==sid and attempt['state']==BEFORE_STATE[phase],'Fault durable state/session differs')
    require(row['http_after_fault']==row['http_before']+(1 if phase in KNOWN or phase=='timeout' else 0),'Fault HTTP delta differs');prepared=life.read(directory/'attempts'/attempt['id']/'prepared.json');reservation=json.loads(attempt['reservation']);require(reservation['input_tokens']==prepared['input_tokens'] and reservation['output_tokens']==desc['native_budget']['max_output_tokens'] and reservation.get('no_retry') is True,'Native reservation/caps differ');row['reservation']=reservation
    owner_path=root/'worker_mailbox/OWNER.json';owner=life.read(owner_path) if owner_path.exists() else {};require(owner.get('worker_sha256')==worker_sha and owner.get('session_id')==sid and owner.get('descriptor')==desc,'Fault worker launch binding differs');row['launch_binding']=dict(worker_sha256=owner['worker_sha256'],session_id=sid,generation=owner['generation'],pid=owner['pid'],source='SERVER_VALIDATED_LAUNCH_NOT_FINAL_HARD_EXIT_DIGEST')
    if phase=='after_intent':count_expect(row['native_before'],row['native_after_fault'],0,0,0)
    elif phase in ('after_native_commit','after_registry_commit'):count_expect(row['native_before'],row['native_after_fault'],4,1,1)
    else:count_expect(row['native_before'],row['native_after_fault'],1,0,0)
    code,value=call(root,'resume',group=group_name,case=case_id);row.update(resume_exit_code=code,resume_status=value.get('status'),registry_after_resume=reg.status(),native_after_resume=native_counts(directory),http_after_resume=http_count(directory),accounting_after_resume=accounting_proof(reg));save()
    require(row['http_after_resume']==row['http_after_fault'],'Recovery sent HTTP');resumed=state_by_id(row['registry_after_resume']);require(set(resumed)==set(after),'Recovery added/lost attempt');require(all(resumed[ident]==old for ident,old in prior.items()),'Recovery changed prior committed attempts')
    expected='COMMITTED' if phase in KNOWN else 'UNKNOWN';require(resumed[attempt['id']]['state']==expected,'Recovery outcome differs');require(json.loads(resumed[attempt['id']]['reservation'])==reservation,'Recovery changed/reissued reservation')
    if phase in KNOWN:
     require(code==0 and value.get('status')=='RECONCILED','Known response not reconciled');require(all(a['state']=='COMMITTED' for a in resumed.values()),'Known recovery left unresolved attempt')
     if phase in ('after_native_commit','after_registry_commit'):require(row['native_after_resume']==row['native_after_fault'],'Recovery duplicated native commit')
     else:count_expect(row['native_after_fault'],row['native_after_resume'],3,1,1)
     count_expect(row['native_before'],row['native_after_resume'],4,1,1);require(not row['accounting_after_resume']['outstanding_reservations'],'Known commit left outstanding reservation')
     session=next(s for s in row['registry_after_resume']['sessions'] if s['id']==sid)
     if session['state']=='ACTIVE' and not reg.stopped():
      old_counts=native_counts(directory);old_http=http_count(directory);old_registry=reg.status();replay=good(root,'execute','--session',sid,'--worker','warm','--command-id',command_id,group=group_name,case=case_id,expected='PASS')
      require(replay.get('replayed_response') is True and replay.get('new_http_mock_calls')==0 and reg.status()==old_registry and native_counts(directory)==old_counts and http_count(directory)==old_http,'Known command replay advanced state or sent again');row['replay']=dict(status='PASS',new_http_mock_calls=0,replayed_response=True)
     else:row['replay']=dict(status='UNKNOWN_NOT_ATTEMPTED',reason='Public execute preconditions do not allow replay; no bypass')
     row['status']='PASS';save()
    else:
     require(code!=0 and value.get('status')=='BLOCKED_UNKNOWN','Uncertain outcome was not blocked')
     if value.get('worker_retirement'):raise ProofUnknown('Live worker retirement unconfirmed; stop without starting another root')
     require(row['native_after_resume']==row['native_after_fault'],'Unknown recovery changed native event counts');outstanding=row['accounting_after_resume']['outstanding_reservations'];require(any(a['attempt_id']==attempt['id'] and a['state']=='UNKNOWN' and a['reservation']==reservation for a in outstanding),'UNKNOWN reservation lost')
     # Negative rejection probes only: UNKNOWN has already been established.
     # These public calls must not admit a request, reset state or grant budget.
     invariant=rejection_snapshot(root,reg,descriptors);row['negative_rejection_probes']=[];save()
     again_code,again=call(root,'resume',group=group_name,case=case_id)
     require(again_code!=0 and again.get('status')=='BLOCKED_UNKNOWN','Repeated UNKNOWN resume was not blocked')
     if again.get('worker_retirement'):raise ProofUnknown('Repeated resume cannot prove old worker retired')
     require(rejection_snapshot(root,reg,descriptors)==invariant,'Repeated UNKNOWN resume changed HTTP/native/attempt/reservation/accounting')
     row['negative_rejection_probes'].append(dict(probe='REPEATED_RESUME',status='PASS',exit_code=again_code,result_status=again['status'],all_six_session_invariants_unchanged=True,new_http=0));save()
     reject_id='reject-unknown-'+phase+'-'+sid[:12]
     reject_code,reject=call(root,'execute','--session',sid,'--worker','warm','--command-id',reject_id,group=group_name,case=case_id)
     require(reject_code!=0 and reject.get('status')=='ERROR' and reject.get('error_code')=='PRECONDITION_FAILED' and 'Unreconciled attempt' in reject.get('message',''),'UNKNOWN execute rejection proof missing or rejected for a different reason')
     require(rejection_snapshot(root,reg,descriptors)==invariant,'UNKNOWN execute rejection probe changed HTTP/native/attempt/reservation/accounting')
     row['negative_rejection_probes'].append(dict(probe='NEW_COMMAND_ID_EXECUTE_MUST_BE_REJECTED',status='PASS',command_id=reject_id,exit_code=reject_code,error_code=reject['error_code'],all_six_session_invariants_unchanged=True,new_http=0,request_admission_permitted=False));row['negative_probe_invariant']=invariant
     row.update(status='PASS',quarantined=True,resend_permitted=False);group.update(status='PASS_QUARANTINED',quarantined=True,root_reuse_forbidden=True);save() # no further execute, including rejection probes, on this root
   require(group.get('quarantined') is True,'Each root must end quarantined');save()
  require(len(matrix['cases'])==8 and {r['phase'] for r in matrix['cases']}==set(BEFORE_STATE),'Eight-phase coverage incomplete');require({r['session_id'] for r in matrix['cases']}=={session_key(d) for d in descriptors},'Six-session coverage incomplete');matrix.update(status='PASS_NATIVE_FAULT_MATRIX',cases_passed=8,sessions_covered=6,roots_retained=4,all_final_roots_quarantined=True,savings_proven=False);save();return matrix
 except BaseException as exc:
  matrix.update(status='UNKNOWN_EVIDENCE_RETAINED' if isinstance(exc,(TimeoutError,ProofUnknown)) else 'FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),no_retry_or_resend=True,roots_retained=True)
  if matrix['groups']:matrix['groups'][-1].update(quarantined=True,root_reuse_forbidden=True)
  save();raise

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--freeze',type=Path,default=Path(__file__).with_name('BENCH_CODE_FREEZE.json'));parser.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));args=parser.parse_args();result=run(args);print(json.dumps(dict(status=result['status'],cases_passed=result['cases_passed'],sessions_covered=result['sessions_covered'],operational_ready=False)))
if __name__=='__main__':main()
