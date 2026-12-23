"""Fault-injection shim: only delay startup and cleanup of actual serve().
No worker.main call is issued; no Engine or model request is initialized.
"""
import argparse,json,os,sys,time
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--serve',type=Path,required=True);args=ap.parse_args();launch=json.loads(args.serve.read_text());root=Path(launch['root']);request=json.loads((root/'sessions'/launch['session_id']/'request.json').read_text());runtime=Path(request['runtime_root']).resolve();assert runtime in (Path('E:/r3b/ex638').resolve(),Path('E:/r3b/exa25').resolve())
def deny(event,detail):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Protocol probe network denied')
sys.addaudithook(deny);adapter=Path(__file__).resolve().parents[3];sys.path.insert(0,str(runtime));import pipeline_v2,pipeline_v2.experiments
assert Path(pipeline_v2.__file__).resolve().parent.parent==runtime;pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,persistent,session_cache
original_package=life.package;first=True

def slow_package(*a,**k):
 global first
 if first:first=False;time.sleep(35)
 return original_package(*a,**k)
life.package=slow_package;original_close=session_cache.SessionCache.close

def slow_close(self):
 (root/'probe-close-begin.json').write_text(json.dumps(dict(at=time.time(),pid=os.getpid())))
 time.sleep(2)
 try:return original_close(self)
 finally:(root/'probe-close-end.json').write_text(json.dumps(dict(at=time.time(),pid=os.getpid())))
session_cache.SessionCache.close=slow_close
persistent.serve(args.serve)
