"""Reverse-order independent native fixtures and physical write isolation probe."""
import argparse,hashlib,json,sqlite3,subprocess,sys,tempfile,time
from pathlib import Path
from .engine_probe import prepare_scope_fixture,write
from .__main__ import load,digest
from .checks import guard_output
COMPARE=('initial_state_sha256','initial_context_sha256','after_context_sha256','candidate_ids')
def file_hashes(roots):
 paths=[p for root in roots for p in (root/'prefix.jsonl',root/'native/events.sqlite3')]
 if any(not p.is_file() for p in paths):raise ValueError('Expected closed native fixture DB or prefix missing')
 return {str(p):digest(p) for p in paths}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--recover-root',type=Path);ap.add_argument('--fixture-timeout-seconds',type=int,default=600);ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_r36a_replay'));args=ap.parse_args();
 if not 1<=args.fixture_timeout_seconds<=600:raise ValueError('Fixture timeout must be 1..600 seconds')
 guard_output(args.output,[args.assets_root/'cache/ag_r32a1_20261219',args.assets_root/'cache/cm4-runs',Path('E:/r3b/p')])
 if args.recover_root:
  from .recover_isolation import recover
  recover(args.recover_root,args.output,args.assets_root);return
 forward=load(args.output/'ENGINE_MATRIX.json');matrix=load(args.output/'MATRIX.json')
 if len(forward['sessions'])!=6 or not all(s['status']=='PASS' for s in forward['sessions']):raise ValueError('Complete six-session forward proof required before reverse test')
 worker=Path(__file__).with_name('native_engine_worker.py').resolve();worker_sha=digest(worker)
 parent_paths={args.assets_root/'cache/ag_r32a1_20261219/capture_root/ledgers'/f'{case}.txt.jsonl' for case in ('016438','053591')}
 parent_hashes={str(p):digest(p) for p in parent_paths};results=[];directories=[];started=time.perf_counter()
 with tempfile.TemporaryDirectory(prefix='r36iso-') as temporary:
  for index,old in enumerate(reversed(forward['sessions'])):
   selected=next(s for s in matrix['scopes'] if s['scope']['search_query_id']==old['scope']['search_query_id']);scope=dict(selected['scope'],sq_order=selected['sq_order']);directory=Path(temporary)/str(index)
   before=file_hashes(directories);request,proof=prepare_scope_fixture(scope,old['variant'],directory,args.assets_root)
   try:
    run=subprocess.run([sys.executable,'-I','-B',str(worker),'--request',str(directory/'request.json')],capture_output=True,text=True,encoding='utf8',timeout=args.fixture_timeout_seconds)
    native=json.loads(run.stdout) if run.returncode==0 else dict(status='UNKNOWN',blocker='Native reverse child failed',exit_code=run.returncode,stderr=run.stderr[-2500:])
   except subprocess.TimeoutExpired:native=dict(status='UNKNOWN',blocker='Native reverse child timeout')
   unchanged=all(digest(Path(p))==h for p,h in before.items());comparison={field:native.get(field)==old.get(field) for field in COMPARE}
   result=dict(scope=old['scope'],variant=old['variant'],sq_order=old['sq_order'],native_status=native['status'],forward_reverse_equal=comparison,other_closed_fixture_files_unchanged=unchanged,status='PASS' if native['status']=='PASS' and unchanged and all(comparison.values()) else 'UNKNOWN',native=native,observation_provenance=proof)
   results.append(result);directories.append(directory)
   write(args.output/'ISOLATION_MATRIX.json',dict(profile='FRESH_NATIVE_REVERSE_ORDER',fixture_child_timeout_seconds=args.fixture_timeout_seconds,timeout_scope='Local offline fixture wall allowance only, not provider/runtime caps',sessions=results,complete=False,mutation_probe='NOT_YET_RUN',r36b_allowed=False))
   print(json.dumps(dict(reverse_index=index,variant=old['variant'],search_query_id=old['scope']['search_query_id'],status=result['status'])),flush=True)
   if result['status']!='PASS':raise RuntimeError('Reverse native check failed/unknown; evidence checkpoint preserved')
  before=file_hashes(directories);target=directories[0]/'native/events.sqlite3'
  with sqlite3.connect(target) as db:
   db.execute('CREATE TABLE r36_fixture_isolation_probe(marker TEXT NOT NULL)');db.execute('INSERT INTO r36_fixture_isolation_probe VALUES (?)',('isolated-native-copy-only',));db.commit()
  changed=digest(target)!=before[str(target)];other_unchanged=all(digest(Path(p))==h for p,h in before.items() if p!=str(target))
  parents_unchanged=all(digest(Path(p))==h for p,h in parent_hashes.items());worker_unchanged=digest(worker)==worker_sha
  result=dict(profile='FRESH_NATIVE_REVERSE_ORDER',fixture_child_timeout_seconds=args.fixture_timeout_seconds,timeout_scope='Local offline fixture wall allowance only, not provider/runtime caps',sessions=results,complete=True,mutation_probe=dict(status='PASS' if changed and other_unchanged and parents_unchanged else 'FAIL',mutated_native_fixture_db_changed=changed,other_five_native_databases_and_all_prefixes_unchanged=other_unchanged,parent_ledgers_unchanged=parents_unchanged,mutation_kind='Separate diagnostic SQLite table in already-closed fixture only; no source ledger or authority modification'),worker_sha256=worker_sha,worker_unchanged=worker_unchanged,parent_hashes_before_after=parent_hashes,all_reverse_and_physical_isolation_checks_pass=all(r['status']=='PASS' for r in results) and changed and other_unchanged and parents_unchanged and worker_unchanged,authority_scope='Native authority still requires separate completeness review; physical isolation is not grant proof',r36b_allowed=False,wall_seconds=time.perf_counter()-started)
  write(args.output/'ISOLATION_MATRIX.json',result)
 print(json.dumps(dict(sessions=len(results),physical_isolation=result['mutation_probe']['status'])))
if __name__=='__main__':main()
