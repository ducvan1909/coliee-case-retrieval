"""Nonadmitting historical mailbox recovery. Inspect by default; explicit --apply.
Never calls package(), worker, Engine, provider, reserve, execute or resume.
"""
import argparse,contextlib,hashlib,json,os,sqlite3,subprocess,sys,tempfile,re
from pathlib import Path
from . import persistent as p,lifecycle as life
from .core import Registry,session_key,binding
from .cli_errors import FixtureArgumentParser,CLIUsageError,failure
LINEAGES=('169a04d4e880330afc9a36c9816b2486841b7102','77e2639cc208c679bb67a94cb5d352581c0ae182')
def require(ok):
 if not ok:raise ValueError('Historical mailbox proof incomplete or changed')
def encode(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
def fingerprint(value):return hashlib.sha256(encode(value)).hexdigest()
def git_bytes(commit,name):return subprocess.check_output(['git','-C',str(Path(__file__).resolve().parents[3]),'show',commit+':'+name],stderr=subprocess.DEVNULL)
def validate(args,root):
 require(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,80}',args.command_id)))
 repo=Path(__file__).resolve().parents[3];freeze_path=args.historical_freeze.resolve();require(p.sha(freeze_path)==args.expected_freeze_sha256);freeze=p.read(freeze_path);code=freeze['code'];require(len(code)==40)
 lineage=None
 for commit in LINEAGES:
  tracked=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only',commit,'pipeline_v2/experiments/cm4_r36_runner'],stderr=subprocess.DEVNULL).decode().splitlines();keys={Path(name).name for name in tracked if name.endswith('.py') or name.endswith('/approved.json')}|{'base_adapter/'+name for name in life.BASE_ADAPTER_PATHS}
  if set(code)==keys and all(hashlib.sha256(git_bytes(commit,('' if name.startswith('base_adapter/') else 'pipeline_v2/experiments/cm4_r36_runner/')+name.removeprefix('base_adapter/'))).hexdigest()==expected for name,expected in code.items()):lineage=commit;break
 require(lineage is not None);catalog=json.loads(git_bytes(lineage,'pipeline_v2/experiments/cm4_r36_runner/approved.json'));desc=next(d for d in catalog if session_key(d)==args.session)
 marker=p.read(root/'FIXTURE.json');require(marker==dict(profile=life.PROFILE,root=str(root),owner=life.owner(),operational_ready=False));manifest=p.read(root/'FIXTURE_MANIFEST.json');require(manifest['code']==code and manifest['sessions']==catalog and manifest['root']==str(root) and manifest['owner']==life.owner() and manifest['operational_ready'] is False)
 seal=p.read(root/'FIXTURE_SEAL.json');require(seal==dict(profile=life.PROFILE,manifest_sha256=p.sha(root/'FIXTURE_MANIFEST.json'),preflight_sha256=p.sha(root/'FIXTURE_PREFLIGHT.json'),operational_ready=False))
 for rel,expected in manifest['inputs'].items():
  path=(root/rel).resolve();require(path.is_relative_to(root) and path.is_file() and p.sha(path)==expected)
 reg=Registry(root/'registry');require(reg.identity==manifest['registry_identity']);state=reg.status();require(all(a['state']=='COMMITTED' for a in state['attempts']))
 box=root/'worker_mailbox';command=p.read(box/'commands'/str(args.command_id+'.json'));require(command['command_id']==args.command_id and command['session_id']==args.session and command['generation']==args.generation and command['descriptor']==desc and command['worker_sha256']==code['native_worker.py'] and command['owner']==life.owner())
 pending=p.read_optional(box/'PENDING.json');require(pending is None or pending==command);reply_file=box/'replies'/str(args.command_id+'.json');reply=p.checked_reply(reply_file,command);require(reply['status']=='PASS');ack=p.read_optional(box/'acks'/str(args.command_id+'.json'));expected_ack=dict(command_id=args.command_id,generation=args.generation,reply_sha256=p.sha(reply_file));require(ack is None or ack==expected_ack)
 if pending is None:require(ack==expected_ack)
 new=[a for a in state['attempts'] if a['id'] not in command['before_attempt_ids'] and a['session_id']==args.session];require(len(new)==1);attempt=new[0];rid=attempt['native_id'];receipt=json.loads(attempt['receipt']);reserve=json.loads(attempt['reservation']);require(receipt['_registry_validated'] is True and receipt['session_id']==args.session and receipt['native_request_id']==rid and receipt['attempt_id']==attempt['id'])
 native_proof=verify_native_artifacts(root,args,desc,command,reply,attempt,receipt,reserve,state);require(reg.status()==state)
 return dict(command=command,reply=reply,pending=pending,ack=ack,expected_ack=expected_ack,registry=reg,state=state,native_db=native_proof['native_db'],native_db_sha256=native_proof['native_db_sha256'],lineage=lineage)
def verify_native_artifacts(root,args,desc,command,reply,attempt,receipt,reserve,state):
 rid=attempt['native_id']
 session=next(s for s in state['sessions'] if s['id']==args.session);require(session['head']==attempt['native_head']==reply['final_head']);directory=root/'sessions'/args.session;database=directory/'native/events.sqlite3';require(not Path(str(database)+'-wal').exists() and not Path(str(database)+'-journal').exists());before_db=p.sha(database);require(before_db==reply['native_db_sha256'])
 db=sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)
 try:events=[dict(seq=n,**json.loads(body)) for n,body in db.execute('SELECT seq,record FROM events ORDER BY seq')]
 finally:db.close()
 require([e['seq'] for e in events]==list(range(1,len(events)+1)) and fingerprint(events)==session['head'] and len(events)==reply['native_event_count']);prefix=(directory/'prefix.jsonl').read_bytes();require(hashlib.sha256(prefix).hexdigest()==desc['prefix_sha256']);original=[json.loads(line) for line in prefix.splitlines() if line.strip()];require(events[:len(original)]==original)
 prior=p.read(directory/'attempts'/attempt['id']/'prior.json');prior_count=prior['event_count'];require(type(prior_count) is int and 0<prior_count<len(events) and fingerprint(events[:prior_count])==prior['head']==command['before_head'])
 suffix=events[prior_count:];admitted=[e for e in suffix if e.get('kind')=='request_admitted' and e.get('request_id')==rid];require(len(admitted)==1);admission=admitted[0];require(admission['seq']==prior_count+1)
 next_admission=next((e['seq'] for e in suffix if e.get('kind')=='request_admitted' and e['seq']>admission['seq']),len(events)+1);window=[e for e in suffix if admission['seq']<e['seq']<next_admission]
 received=[e for e in window if e.get('kind') in ('request_result','request_reconciled') and e.get('request_id')==rid];require(len(received)==1);native=received[0];aid=fingerprint([rid,'action']);starts=[e for e in window if e.get('kind')=='action_started' and e.get('action_id')==aid and e.get('request_id')==rid];require(len(starts)==1);ends=[e for e in window if e.get('kind')=='action_result' and e.get('action_id')==aid and e['seq']>starts[0]['seq']];require(len(ends)==1 and ends[0]['status']=='success' and starts[0]['action']==native['action'])
 require(native['status']=='success' and native['received_response'] is True and native['raw_model_reply']==receipt['action'] and native['transport_metadata']==receipt['metadata']);require(native['input_tokens']==receipt['input_tokens']<=reserve['input_tokens'] and native['output_tokens']==receipt['output_tokens']<=reserve['output_tokens']);require(admission['cm_search_query_id']==desc['scope']['search_query_id'])
 folder=directory/'attempts'/attempt['id'];prepared=p.read(folder/'prepared.json');m=prepared['manifest'];payload=prepared['payload'];require(attempt['id']==binding([args.session,rid]));require(receipt['payload_binding']==attempt['payload_binding']==fingerprint([args.session,rid,payload,m]));saved_receipt=p.read(folder/'receipt.json');require(saved_receipt=={k:v for k,v in receipt.items() if k!='_registry_validated'});require(m['request_id']==rid and ('request_id' not in prepared or prepared['request_id']==rid));success=p.read(folder/'guard.success');guard=success['binding'];sdk=p.read(directory/'transport/openrouter_requests'/rid/'attempt.json');require(sdk['request_id']==guard['request_id']==rid and sdk['body_sha256']==fingerprint(sdk['body']) and sdk['payload_sha256']==guard['payload_sha256']==fingerprint(payload));require(guard['schema_sha256']==fingerprint(m['schema']) and guard['canonical_sha256']==fingerprint(m['excerpts']) and guard['aliases_sha256']==fingerprint(m['wire_aliases']) and guard['spec_sha256']==fingerprint(m.get('cm_prompt_spec')) and guard['source_revision']==m['source_revision'] and guard['admission_sha256']==fingerprint(dict(admission,payload_sha256=m['payload_sha256'])))
 http=[json.loads(line) for line in (directory/'HTTP_MOCK.jsonl').read_text(encoding='utf8').splitlines()];require(len(http)==len([a for a in state['attempts'] if a['session_id']==args.session]));target=[r for r in http if r['native_id']==rid];require(len(target)==1 and target[0]['attempt_id']==attempt['id'])
 request=p.read(directory/'request.json');assets=Path(request['assets_root']).resolve();views={Path('E:/r3b/ex638').resolve():Path('E:/r3b/as638').resolve(),Path('E:/r3b/exa25').resolve():Path('E:/r3b/asa25').resolve()};runtime=Path(request['runtime_root']).resolve();require(runtime in views and assets==views[runtime] and request['runner_descriptor']==desc and request['runtime_commit']==desc['runtime']);plan=p.read(directory/'PLAN.json');require(plan==original[0]['config']['cm23']['run_binding']['local_plan'] and plan['settings']['budget']==desc['native_budget'])
 canonical={e['ref']:e for e in m['excerpts']};require(len(canonical)==len(m['excerpts'])==len(payload['excerpts']));seen=set()
 for wire in payload['excerpts']:
  ref=m['wire_aliases'].get(wire['ref'],wire['ref']);require(ref not in seen);seen.add(ref);record=canonical[ref];case=record['case_id'];require(Path(case).name==case);source=assets/'data/task1_train_files_2026/cases'/case;raw=source.read_bytes();start,end=record['span_bytes'];require(hashlib.sha256(raw).hexdigest()==record['source_hash']==plan['manifest']['files'][source.relative_to(assets).as_posix()]['sha256'] and raw[start:end].decode('utf8')==record['text'] and all(wire[k]==record[k] for k in ('case_id','span_bytes','text')))
 require(seen==set(canonical));require(p.sha(database)==before_db)
 return dict(native_db=database,native_db_sha256=before_db)

def recover(args):
 sys.addaudithook(life.deny_network);root=life.safe_root(args.root)
 for item in root.rglob('*'):require(not item.is_symlink() and not (hasattr(item,'is_junction') and item.is_junction()))
 if args.result_output:require(not args.result_output.exists() and args.result_output.absolute().parent==Path(tempfile.gettempdir()).resolve() and bool(re.fullmatch(r'mailbox-recovery-[0-9a-f]{8,64}\.json',args.result_output.name)) and not args.result_output.resolve().is_relative_to(root))
 with life.lease(root),p.lock(root/'worker_operation.sqlite3'),p.lock(root/'worker_owner.sqlite3'),p.lock(root/'worker_dispatch.sqlite3'):
  proof=validate(args,root);result=dict(status='RECOVERY_READY' if proof['pending'] is not None else 'ALREADY_CLEAN',committed=True,verification_scope='TARGET_ATTEMPT_NATIVE_PROOF_ALL_REGISTRY_COMMITTED',new_http_mock_calls=0,historical_http_mock_calls=proof['reply'].get('http_mock_calls'),new_inference_latency_ms=None,new_inference_latency_status='UNKNOWN_NO_NEW_REQUEST',operational_ready=False,no_automatic_retry=True,lineage=proof['lineage'],continuation_across_revision='NOT_SUPPORTED',apply=bool(args.apply))
  if args.apply:
   if proof['pending'] is not None:p._ack(root/'worker_mailbox',proof['command'],proof['reply'],replayed=True)
   require(proof['registry'].status()==proof['state'] and p.sha(proof['native_db'])==proof['native_db_sha256']);result['status']='RECOVERED_ACK_CLEANUP_ONLY'
  if args.result_output:
   with args.result_output.open('x',encoding='utf8') as stream:json.dump(dict(result,recovered_result=proof['reply']),stream,ensure_ascii=False,indent=2)
  return result
def main():
 parser=FixtureArgumentParser(description=__doc__)
 for name in ('root','historical-freeze','expected-freeze-sha256','command-id','session','generation'):parser.add_argument('--'+name,required=True,type=Path if name in ('root','historical-freeze') else str)
 parser.add_argument('--apply',action='store_true');parser.add_argument('--result-output',type=Path)
 try:args=parser.parse_args();result=recover(args)
 except CLIUsageError as exc:result=failure(exc)
 except p.MailboxCleanupError as exc:result=exc.public_result
 except (ValueError,KeyError,TypeError,IndexError,StopIteration,FileNotFoundError,json.JSONDecodeError,subprocess.CalledProcessError):result=dict(status='BLOCKED_PROOF',operational_ready=False,new_http_mock_calls=0,no_automatic_retry=True)
 except (PermissionError,sqlite3.OperationalError):result=dict(status='BLOCKED_RESOURCE_OR_ACTIVE_WORKER',operational_ready=False,new_http_mock_calls=0,no_automatic_retry=True)
 print(json.dumps(result,sort_keys=True));raise SystemExit(0 if result['status'] in ('RECOVERY_READY','ALREADY_CLEAN','RECOVERED_ACK_CLEANUP_ONLY') else 2)
if __name__=='__main__':main()
