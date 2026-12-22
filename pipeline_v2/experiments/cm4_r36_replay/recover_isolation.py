"""Recover interrupted isolation state only from validated retained native databases."""
import json,sqlite3,subprocess,sys,tempfile,time
from pathlib import Path
from .__main__ import load,digest
from .engine_probe import write
from .isolation_probe import file_hashes,COMPARE

def validate_recovered_state(request,reference,native,saved=None):
 if request.get('scope')!=reference.get('scope') or request.get('variant')!=reference.get('variant'):raise ValueError('Recovered scope/variant mismatch')
 if request.get('prefix_sha256')!=reference.get('source_prefix_sha256'):raise ValueError('Recovered prefix mismatch')
 if native.get('db_unchanged') is not True or native.get('suffix_kinds')!=['action_started','action_result','request_admitted']:raise ValueError('Recovered native database proof incomplete')
 for field in COMPARE+('native_prepared_request_id','source_prefix_sha256'):
  if field not in native or field not in reference or native[field]!=reference[field]:raise ValueError('Recovered field mismatch: '+field)
 if saved:
  if saved.get('scope')!=reference['scope'] or saved.get('variant')!=reference['variant']:raise ValueError('Saved checkpoint scope differs')
  for field in COMPARE:
   if native[field]!=saved.get('native',{}).get(field):raise ValueError('Saved checkpoint state differs')
 return True

def recover(root,output,assets_root):
 root=Path(root).resolve();output=Path(output);assets_root=Path(assets_root)
 if not root.is_relative_to(Path(tempfile.gettempdir()).resolve()) or not root.name.startswith('r36iso-'):raise ValueError('Only retained isolated temp root accepted')
 forward=load(output/'ENGINE_MATRIX.json');checkpoint=load(output/'ISOLATION_MATRIX.json');previous=list(checkpoint['sessions'])
 if not (output/'ISOLATION_PRE_RECOVERY.json').exists():write(output/'ISOLATION_PRE_RECOVERY.json',checkpoint)
 if len(forward['sessions'])!=6:raise ValueError('Six forward checks required')
 directories=[root/str(i) for i in range(6)];initial_files=file_hashes(directories)
 parents={str(assets_root/'cache/ag_r32a1_20261219/capture_root/ledgers'/f'{case}.txt.jsonl'):None for case in ('016438','053591')};parents={p:digest(p) for p in parents};results=[];started=time.perf_counter()
 for index,old in enumerate(reversed(forward['sessions'])):
  directory=directories[index]
  if directory.resolve().parent!=root or directory.is_symlink() or (hasattr(directory,'is_junction') and directory.is_junction()):raise ValueError('Retained fixture directory escapes recovery root')
  request=load(directory/'request.json')
  if Path(request.get('directory','')).resolve()!=directory.resolve() or request.get('fixture') is not True:raise ValueError('Retained request directory/fixture attestation differs')
  if request['scope']!=old['scope'] or request['variant']!=old['variant'] or request['prefix_sha256']!=old['source_prefix_sha256']:raise ValueError('Retained root scope/variant/prefix differs')
  before=file_hashes(directories)
  run=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('recovery_worker.py').resolve()),'--request',str(directory/'request.json')],capture_output=True,text=True,encoding='utf8',timeout=180)
  if run.returncode:raise RuntimeError('Read-only recovery failed: '+run.stderr[-2500:])
  native=json.loads(run.stdout);fields={k:native.get(k)==old.get(k) for k in COMPARE+('native_prepared_request_id','source_prefix_sha256')}
  saved=previous[index] if index<len(previous) else None
  validate_recovered_state(request,old,native,saved)
  saved_equal=not saved or saved['scope']==old['scope'] and saved['variant']==old['variant'] and all(native[k]==saved['native'][k] for k in COMPARE)
  unchanged=before==file_hashes(directories)
  if not all(fields.values()) or not saved_equal or not unchanged:raise ValueError('Recovered committed state differs from forward/checkpoint')
  result=dict(scope=old['scope'],variant=old['variant'],sq_order=old['sq_order'],status='PASS',native_status='RECOVERED_COMMITTED_STATE_NOT_LOST_STDOUT',forward_reverse_equal=fields,saved_checkpoint_state_equal=saved_equal,read_only_recovery_files_unchanged=unchanged,native=native,original_worker_negative_tests='Use separately verified forward session; lost reverse stdout is not fabricated')
  results.append(result);write(output/'ISOLATION_RECOVERY_PROGRESS.json',dict(sessions=results,complete=False,root=str(root)))
  print(json.dumps(dict(recovered=index+1,status='PASS',variant=old['variant'],sq_order=old['sq_order'])),flush=True)
 before=file_hashes(directories);target=directories[0]/'native/events.sqlite3'
 with sqlite3.connect(target) as db:db.execute('CREATE TABLE r36_fixture_isolation_probe(marker TEXT NOT NULL)');db.execute('INSERT INTO r36_fixture_isolation_probe VALUES (?)',('isolated-recovered-copy-only',));db.commit()
 changed=digest(target)!=before[str(target)];others=all(digest(p)==h for p,h in before.items() if p!=str(target));parent_unchanged=all(digest(p)==h for p,h in parents.items())
 if not (changed and others and parent_unchanged):raise ValueError('Recovered fixture mutation isolation failed')
 write(output/'ISOLATION_MATRIX.json',dict(profile='RECOVERED_COMMITTED_NATIVE_REVERSE_ORDER',sessions=results,complete=True,all_reverse_and_physical_isolation_checks_pass=True,mutation_probe=dict(status='PASS',mutated_native_fixture_db_changed=changed,other_five_native_databases_and_all_prefixes_unchanged=others,parent_ledgers_unchanged=parent_unchanged,mutation_kind='Diagnostic SQLite table only, after six retained states validated'),recovery=dict(root=str(root),prior_stdout_checkpoints=len(previous),recovered_committed_states=6,byte_continuity_during_interruption='UNKNOWN_NO_PRIOR_DB_BYTE_HASHES',logical_states_revalidated_against_forward_and_saved_checkpoints=True,lost_reverse_negative_test_stdout='NOT_INVENTED'),parent_hashes_before_after=parents,files_before_recovery=initial_files,files_before_mutation=before,worker_sha256=digest(Path(__file__).with_name('native_engine_worker.py')),authority_scope='Physical isolation and committed-state equality only, forward authority negatives are separate',r36b_allowed=False,wall_seconds=time.perf_counter()-started))
 print('Recovered six native states and physical mutation isolation PASS',flush=True)
