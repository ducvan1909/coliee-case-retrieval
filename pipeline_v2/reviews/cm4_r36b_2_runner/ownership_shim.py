"""Delay/mock worker shim for ownership probes; native worker._main is NOT called.
Actual persistent.serve owns leases and command IPC. Mock replies are not native
receipt, cite, delivery-guard or provider evidence. Explicit launch by harness only.
"""
import argparse,hashlib,json,os,sys,tempfile,time
from pathlib import Path

def deny(event,args):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Ownership probe network forbidden')
sys.addaudithook(deny)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--serve',type=Path,required=True);parser.add_argument('--probe-id',required=True);parser.add_argument('--scenario',choices=('coordinator_death','stop'),required=True);args=parser.parse_args();launch=json.loads(args.serve.read_text(encoding='utf8'));root=Path(launch['root']).resolve();require=lambda okay:okay or (_ for _ in ()).throw(ValueError('Shim binding differs'))
 require(root.parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-'));require(args.serve.resolve().parent==root/'worker_mailbox');config=json.loads((root/'OWNERSHIP_PROBE.json').read_text());require(config['probe_id']==args.probe_id and config['scenario']==args.scenario and config['root']==str(root))
 request=json.loads((root/'sessions'/launch['session_id']/'request.json').read_text());runtime=Path(request['runtime_root']).resolve();require(runtime in (Path('E:/r3b/ex638').resolve(),Path('E:/r3b/exa25').resolve()));adapter=Path(__file__).resolve().parents[3];sys.path.insert(0,str(runtime));import pipeline_v2,pipeline_v2.experiments
 require(Path(pipeline_v2.__file__).resolve().parent.parent==runtime);pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
 from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,persistent as p,native_worker as worker,session_cache
 from pipeline_v2.experiments.cm4_r36_runner.core import Registry
 proof=dict(probe_id=args.probe_id,scenario=args.scenario,root=str(root),generation=launch['generation'],pid=os.getpid(),parent_pid=os.getppid(),shim_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),native_requests=0)
 p.write(root/'SHIM_PROCESS.json',proof)
 def mock_main():
  # This replaces only worker.main. No Engine, SDK transport or native admission.
  require(worker.PROTOCOL_META['worker_generation']==launch['generation']);require(not p.free(root/'worker_owner.sqlite3') and not p.free(root/'worker_operation.sqlite3'))
  output=Path(sys.argv[sys.argv.index('--output')+1]);p.write(root/'MOCK_OPERATION_ENTERED.json',dict(proof,command_id=worker.PROTOCOL_META['command_id']));deadline=time.monotonic()+120
  while not (root/'MOCK_RELEASE.json').exists():
   if time.monotonic()>deadline:raise TimeoutError('Mock barrier deadline; retain fixture')
   time.sleep(.02)
  release=p.read(root/'MOCK_RELEASE.json');require(release['probe_id']==args.probe_id and release['generation']==launch['generation'])
  stopped=Registry(root/'registry').stopped();count=p.read(root/'MOCK_DISPATCH_COUNT.json')['count']
  if not stopped:count+=1;p.write(root/'MOCK_DISPATCH_COUNT.json',dict(count=count,scope='ORCHESTRATION_MOCK_ONLY',native_requests=0))
  value=dict(status='UNKNOWN' if stopped else 'PASS',session_id=launch['session_id'],scope=launch['descriptor']['scope'],variant=launch['descriptor']['variant'],backend=launch['backend'],command_id=worker.PROTOCOL_META['command_id'],worker_generation=launch['generation'],worker_pid=os.getpid(),executed_worker_sha256=worker.EXECUTED_WORKER_SHA256,http_mock_calls=0 if stopped else 1,native_requests=0,provider_calls=0,proof_scope='MOCK_WORKER_REPLY_NOT_NATIVE_RECEIPT',mock_stop_checked=stopped)
  if stopped:value['error_code']='MOCK_STOP_BEFORE_DISPATCH'
  p.write(output,value)
 worker.main=mock_main
 original_close=session_cache.SessionCache.close
 def close(cache):
  p.write(root/'MOCK_CLOSE_BEGIN.json',proof);time.sleep(.5)
  try:return original_close(cache)
  finally:p.write(root/'MOCK_CLOSE_END.json',proof)
 session_cache.SessionCache.close=close
 p.serve(args.serve)
if __name__=='__main__':main()
