"""Fixture-only experimental six-session runner. No operational prepare/resume/execute."""
import argparse,hashlib,json,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from .core import Registry,approved_sessions,session_key,accounting,report_path
from .cli_errors import FixtureArgumentParser,emit
from pipeline_v2.experiments.cm4_r36_replay.engine_probe import prepare_scope_fixture
from pipeline_v2.experiments.cm4_r36_replay.checks import guard_output

def write(path,value):path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n')
def registry_smoke():
 with tempfile.TemporaryDirectory(prefix='r36b-reg-') as temp:
  registry=Registry.create(Path(temp)/'registry',approved_sessions())
  for descriptor in approved_sessions():
   sid=session_key(descriptor);native_id='same-native-request-for-variant-isolation';payload='fixture-'+sid
   aid=registry.reserve(sid,native_id,payload,search_query_id=descriptor['scope']['search_query_id'],input_tokens=100,output_tokens=10)
   registry.sending(aid);registry.receive(aid,dict(attempt_id=aid,session_id=sid,native_request_id=native_id,payload_binding=payload,input_tokens=100,output_tokens=10,status='success',received_response=True,unknown=False,cost_usd=None,profile='SYNTHETIC_NOT_NATIVE'))
   registry.commit(aid,'synthetic-head-'+sid)
  return dict(profile='SYNTHETIC_REGISTRY_ONLY',native_review=False,accounting=accounting(registry),registry=registry.status())
def native_fixture(args):
 output=report_path(args.output);guard_output(output,[args.assets_root/'cache',Path('E:/r3b/p'),Path('pipeline_v2/reviews/cm4_r36a_replay').resolve()]);output.mkdir(parents=True,exist_ok=True)
 accepted=json.loads(Path('pipeline_v2/reviews/cm4_r36a_replay/MATRIX.json').read_text(encoding='utf8'));root=Path(tempfile.mkdtemp(prefix='r36b-native-')).resolve();registry=Registry.create(root/'registry',approved_sessions());results=[];started=time.perf_counter();worker_path=Path(__file__).with_name('native_worker.py').resolve();frozen_worker_sha256=hashlib.sha256(worker_path.read_bytes()).hexdigest()
 write(output/'FIXTURE_LOCATION.json',dict(profile='OFFLINE_FIXTURE_LOCATION_NOT_OPERATIONAL_MANIFEST',fixture_root=str(root),registry_root=str(root/'registry'),registry_identity=registry.identity,status='STARTED',frozen_worker_sha256=frozen_worker_sha256,operational_ready=False))
 try:
  descriptors=approved_sessions();descriptors=list(reversed(descriptors)) if args.reverse else descriptors
  if args.smoke_only:descriptors=descriptors[:1]
  for index,descriptor in enumerate(descriptors):
   prior=next(s for s in accepted['scopes'] if all(s['scope'].get(k)==v for k,v in descriptor['scope'].items()));scope=dict(descriptor['scope'],sq_order=prior['sq_order'],request_id=prior['scope']['request_id']);directory=root/str(index)
   request,proof=prepare_scope_fixture(scope,descriptor['variant'],directory,args.assets_root);request['runner_descriptor']=descriptor;write(directory/'request.json',request)
   write(output/'FIXTURE_LOCATION.json',dict(profile='OFFLINE_FIXTURE_LOCATION_NOT_OPERATIONAL_MANIFEST',fixture_root=str(root),registry_root=str(root/'registry'),registry_identity=registry.identity,status='WORKER_STARTING',current_index=index,session_id=session_key(descriptor),request=str(directory/'request.json'),frozen_worker_sha256=frozen_worker_sha256,operational_ready=False))
   if hashlib.sha256(worker_path.read_bytes()).hexdigest()!=frozen_worker_sha256:raise ValueError('Fixture worker changed after local code freeze; no dispatch')
   destination=directory/'RUNNER_RESULT.json';command=[sys.executable,'-I','-B',str(Path(__file__).with_name('native_worker.py').resolve()),'--request',str(directory/'request.json'),'--registry',str(root/'registry'),'--session-id',session_key(descriptor),'--output',str(destination),'--steps',str(args.steps)]
   try:
    child=subprocess.run(command,capture_output=True,text=True,encoding='utf8',timeout=600)
    result=json.loads(destination.read_text(encoding='utf8')) if destination.exists() else dict(status='UNKNOWN',exit_code=child.returncode,error=child.stderr[-3000:])
    if result.get('executed_worker_sha256')!=frozen_worker_sha256:result=dict(status='UNKNOWN',error='Executed worker digest differs from frozen fixture worker',original_result=result)
   except subprocess.TimeoutExpired:
    registry.recover();result=dict(status='UNKNOWN',error='Offline native fixture deadline exceeded; no resend')
   results.append(dict(session_id=session_key(descriptor),scope=descriptor['scope'],variant=descriptor['variant'],result=result))
   report=dict(profile='SOURCE_BACKED_NATIVE_HTTP_MOCK',sessions=results,source_sessions_expected=6,frozen_worker_sha256=frozen_worker_sha256,candidate_inventory_visits=58,bounded_mock_steps=args.steps,semantic_verdicts_proven=False,registry=registry.status(),accounting=accounting(registry),fixture_root=str(root),wall_seconds=time.perf_counter()-started,operational_ready=False)
   write(output/'RUNNER_MATRIX.json',report)
   print(json.dumps(dict(index=index,session_id=session_key(descriptor),status=result.get('status'))),flush=True)
   if result.get('status')!='PASS':return report
  report['six_fixture_workers_pass']=len(results)==6
  report['single_session_diagnostic_only']=bool(args.smoke_only);write(output/'RUNNER_MATRIX.json',report)
  if not args.retain:
   try:
    if root.parent!=Path(tempfile.gettempdir()).resolve() or not root.name.startswith('r36b-native-'):raise ValueError('Unsafe cleanup target')
    shutil.rmtree(root);report['cleanup']='PASS'
   except OSError as exc:report['cleanup']='FAILED_EVIDENCE_RETAINED: '+str(exc)
   write(output/'RUNNER_MATRIX.json',report)
  return report
 except BaseException as exc:
  write(output/'RUNNER_FAILURE.json',dict(error=type(exc).__name__+': '+str(exc),fixture_root=str(root),registry=registry.status(),profile='OFFLINE_FIXTURE_ERROR_PRESERVED'));raise

def main():
 if len(sys.argv)>1 and sys.argv[1] in ('prepare','preflight','verify','seal','status','status-fast','execute','stop','resume','worker-status','worker-stop'):
  from .lifecycle import cli
  result=cli(sys.argv[1:])
  if result.get('status') in ('UNKNOWN','FAIL','BLOCKED_UNKNOWN'):raise SystemExit(1)
  return
 ap=FixtureArgumentParser(description=__doc__);ap.add_argument('command',choices=('registry-smoke','native-fixture','prepare','preflight','verify','seal','status','status-fast','execute','stop','resume','worker-status','worker-stop'));ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_r36b_2_runner'));ap.add_argument('--steps',type=int,default=6);ap.add_argument('--reverse',action='store_true');ap.add_argument('--retain',action='store_true');ap.add_argument('--smoke-only',action='store_true',help='Run first approved session as a diagnostic; cannot establish six-session PASS');args=ap.parse_args()
 if not 1<=args.steps<=12:raise ValueError('Local fixture step allowance 1..12; not a runtime/provider cap')
 if args.command=='registry-smoke':print(json.dumps(registry_smoke(),indent=2))
 else:
  report=native_fixture(args)
  success=all(row['result'].get('status')=='PASS' for row in report.get('sessions',[])) and len(report.get('sessions',[]))==(1 if args.smoke_only else 6) and not str(report.get('cleanup','')).startswith('FAILED')
  if not success:raise SystemExit(1)
if __name__=='__main__':
 try:main()
 except Exception as exc:
  emit(exc);raise SystemExit(2)
