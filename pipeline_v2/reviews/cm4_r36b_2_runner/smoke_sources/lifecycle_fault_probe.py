"""One failpoint on a fresh sealed lifecycle fixture; reconcile without another send."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from . import lifecycle as life
from .core import report_path,session_key,accounting
from .crash_probe import http_count,native_counts

PHASES=('after_intent','after_admission','before_http','timeout','after_send','after_receipt','after_native_commit','after_registry_commit')
KNOWN=('after_send','after_receipt','after_native_commit','after_registry_commit')

def run(root,sid,phase,output):
 sys.addaudithook(life.deny_network);life.require(phase in PHASES,'Unknown fixture failpoint')
 root,manifest,reg=life.package(root);life.verify(root);life.require((root/'FIXTURE_SEAL.json').is_file(),'Fixture seal required');life.require(not reg.status()['attempts'] and not reg.stopped(),'Fault probe requires fresh unstarted sealed fixture')
 life.require(sid in {session_key(d) for d in manifest['sessions']},'Unapproved session')
 output=report_path(output);life.require(not output.exists(),'Never overwrite prior fault evidence');output.parent.mkdir(parents=True,exist_ok=True)
 directory=root/'sessions'/sid;before=http_count(directory);frozen=life.code_pins();started=time.perf_counter();report=dict(profile='R36B1_PUBLIC_CLI_NATIVE_FAULT_MOCK',fixture_root=str(root),session_id=sid,phase=phase,code_pins=frozen,http_before=before,status='STARTED',operational_ready=False)
 def save():report['wall_seconds']=time.perf_counter()-started;life.write(output,report)
 def call(command,*extra):
  life.require(life.code_pins()==frozen,'Code changed after fault probe freeze')
  child=subprocess.run([sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',command,'--root',str(root),*extra],cwd=Path(__file__).resolve().parents[3],capture_output=True,text=True,encoding='utf8',timeout=720)
  try:value=json.loads(child.stdout)
  except ValueError:value=dict(status='UNKNOWN',stderr_tail=child.stderr[-3000:])
  return dict(exit_code=child.returncode,result=value)
 save()
 try:
  report['fault']=call('execute','--session',sid,'--fault',phase);report['registry_after_fault']=reg.status();report['native_after_fault']=native_counts(directory);report['http_after_fault']=http_count(directory);save()
  attempts=report['registry_after_fault']['attempts'];life.require(len(attempts)==1,'Failpoint did not create exactly one native attempt')
  expected_before={'after_intent':'INTENT','after_admission':'INTENT','before_http':'SENDING','timeout':'UNKNOWN','after_send':'SENDING','after_receipt':'RECEIVED','after_native_commit':'RECEIVED','after_registry_commit':'COMMITTED'}[phase]
  life.require(attempts[0]['state']==expected_before,'Unexpected durable failpoint state')
  life.require(report['http_after_fault']==before+(1 if phase in KNOWN or phase=='timeout' else 0),'Unexpected mock HTTP dispatch count')
  report['resume']=call('resume');report['registry_after_resume']=reg.status();report['native_after_resume']=native_counts(directory);report['http_after_resume']=http_count(directory);report['accounting']=accounting(reg);save()
  life.require(report['http_after_resume']==report['http_after_fault'],'Recovery dispatched HTTP')
  expected_after='COMMITTED' if phase in KNOWN else 'UNKNOWN';life.require(report['registry_after_resume']['attempts'][0]['state']==expected_after,'Recovery durable outcome differs')
  life.require(report['resume']['result'].get('status')==('RECONCILED' if phase in KNOWN else 'BLOCKED_UNKNOWN'),'Recovery CLI status differs')
  if phase in ('after_native_commit','after_registry_commit'):life.require(report['native_after_resume']==report['native_after_fault'],'Recovery duplicated native commit')
  if phase in ('after_send','after_receipt'):
   a=report['native_after_fault'];b=report['native_after_resume'];life.require(all(b[k]==a[k]+1 for k in ('request_results','action_started','action_results')) and b['action_errors']==a['action_errors'],'Recovery missing/duplicating native accepted action')
  report.update(status='PASS',retained=True,unknown_resend_permitted=False);save();return report
 except BaseException as exc:
  report.update(status='FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),retained=True);save();raise

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,required=True);ap.add_argument('--session',required=True);ap.add_argument('--fault',choices=PHASES,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();result=run(args.root,args.session,args.fault,args.output);print(json.dumps(dict(status=result['status'],phase=args.fault,operational_ready=False),indent=2))
if __name__=='__main__':main()
