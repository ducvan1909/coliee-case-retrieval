"""Source-backed fixture crash probes; never resends a received request."""
import argparse,json,sqlite3,subprocess,sys,time
from pathlib import Path
from .core import Registry,report_path

def write(path,value):path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n')
def native_counts(directory):
 request=json.loads((directory/'request.json').read_text(encoding='utf8'))
 # Native ledger location is discovered below the owned fixture only.
 paths=list((directory/'native').rglob('*.sqlite3'))+list((directory/'native').rglob('*.sqlite'))
 if not paths:raise ValueError('Native fixture database missing')
 for path in paths:
  db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
  try:
   if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone():
    rows=[json.loads(r[0]) for r in db.execute('SELECT record FROM events ORDER BY seq')]
    return dict(events=len(rows),request_results=sum(r['kind']=='request_result' for r in rows),action_started=sum(r['kind']=='action_started' for r in rows),action_results=sum(r['kind']=='action_result' for r in rows),action_errors=sum(r['kind']=='action_result' and r.get('status') not in ('success','duplicate') for r in rows))
  finally:db.close()
 raise ValueError('Native events table missing')
def http_count(directory):
 path=directory/'HTTP_MOCK.jsonl';return len(path.read_text(encoding='utf8').splitlines()) if path.exists() else 0

def run(request_path,registry_root,session_id,output,timeout=600):
 output=report_path(output);output.parent.mkdir(parents=True,exist_ok=True);directory=request_path.parent;registry=Registry(registry_root);report=dict(profile='SOURCE_BACKED_NATIVE_CRASH_FIXTURE',session_id=session_id,phases=[],operational_ready=False);worker=Path(__file__).with_name('native_worker.py').resolve()
 write(output,report)
 for phase in ('after_receipt','after_native_commit'):
  report['active_phase']=phase;write(output,report)
  before=http_count(directory);command=[sys.executable,'-I','-B',str(worker),'--request',str(request_path),'--registry',str(registry_root),'--session-id',session_id,'--steps','1']
  started=time.perf_counter()
  try:fault=subprocess.run(command+['--output',str(directory/(phase+'.json')),'--fault',phase],capture_output=True,text=True,encoding='utf8',timeout=timeout)
  except subprocess.TimeoutExpired:
   registry.recover();report.update(status='UNKNOWN',error='Bounded offline crash fixture timed out; no resend',phase=phase);write(output,report);return report
  pending=[r for r in registry.status()['attempts'] if r['state']!='COMMITTED'];row=dict(phase=phase,fault_exit=fault.returncode,http_before=before,http_after_fault=http_count(directory),pending_states=[r['state'] for r in pending],elapsed_fault_seconds=time.perf_counter()-started)
  report['phases'].append(row);write(output,report)
  if fault.returncode!=86 or len(pending)!=1 or pending[0]['state']!='RECEIVED' or http_count(directory)!=before+1:
   row.update(status='FAIL',error=fault.stderr[-3000:]);write(output,report);return report
  counts=native_counts(directory);destination=directory/(phase+'-reconciled.json');started=time.perf_counter()
  try:recovered=subprocess.run(command+['--output',str(destination),'--reconcile-received'],capture_output=True,text=True,encoding='utf8',timeout=timeout)
  except subprocess.TimeoutExpired:
   registry.recover();report.update(status='UNKNOWN',error='Bounded offline reconciliation timed out; no resend',phase=phase);write(output,report);return report
  proof=json.loads(destination.read_text(encoding='utf8')) if destination.exists() else dict(status='UNKNOWN',error=recovered.stderr[-3000:]);after=native_counts(directory)
  row.update(reconcile_result=proof,http_after_reconcile=http_count(directory),counts_after_fault=counts,counts_after_reconcile=after,elapsed_reconcile_seconds=time.perf_counter()-started)
  # A result/action already committed before the crash must never be appended twice.
  native_delta_ok=(after==counts) if phase=='after_native_commit' else (after['request_results']==counts['request_results']+1 and after['action_started']==counts['action_started']+1 and after['action_results']==counts['action_results']+1 and after['action_errors']==counts['action_errors'])
  row['status']='PASS' if recovered.returncode==0 and proof.get('status')=='PASS' and proof.get('reconciled_without_http') is True and http_count(directory)==before+1 and native_delta_ok and not any(r['state']!='COMMITTED' for r in registry.status()['attempts']) else 'FAIL'
  write(output,report)
  if row['status']!='PASS':return report
 report['status']='PASS';report.pop('active_phase',None);write(output,report);return report

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--request',type=Path,required=True);ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--session-id',required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();result=run(args.request,args.registry,args.session_id,args.output)
 if result.get('status')!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
