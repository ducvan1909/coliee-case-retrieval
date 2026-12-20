"""Controller protocol and source fences; intentionally no native runtime imports."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import queue
import threading
import time
from importlib.metadata import version

RUNTIMES = ('638ebda3692a0a97057db63a38004526883d7a71', 'a250c887cd636630c6b33bcf67c2e17d1c06d528', 'fcd2e0ffeab91742978bb5a20b3db72934b0a77c')
CASE_RUNTIME = dict(zip(('024310.txt','053591.txt','016438.txt','038947.txt','028250.txt'), (RUNTIMES[0],RUNTIMES[0],RUNTIMES[1],RUNTIMES[2],RUNTIMES[2])))

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def verify(root, code):
    root = Path(root).resolve(strict=True)
    if not code:
        raise ValueError('Missing runtime code pins')
    for name, expected in code.items():
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Runtime pin differs: '+name)

def runner_binding():
    adapter_root=Path(__file__).resolve().parents[3]
    supplemental=list(Path(__file__).parent.rglob('*.py'))+[adapter_root/'pipeline_v2/experiments/cm4_r32_runtime_compat'/name for name in ('__init__.py','delivery_guard.py','openrouter_guard.py')]
    pins={p.relative_to(adapter_root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in supplemental}
    return dict(adapter_pins=pins,python_version=sys.version,executable=str(Path(sys.executable).resolve()),packages={name:version(name) for name in ('requests','urllib3','tokenizers','jinja2','jsonschema')})

class Worker:
    def __init__(self, runtime_root, assets_root, runtime, code):
        initialization_started=time.perf_counter()
        if runtime not in RUNTIMES:
            raise ValueError('Runtime outside approved pilot')
        from pipeline_v2.experiments.cm4_r32_runtime_compat.core import git_sources
        source_map=git_sources(Path(__file__).resolve().parents[3],runtime)
        attestation={name:hashlib.sha256(data).hexdigest() for name,data in source_map.items()}
        if any(name not in attestation or attestation[name]!=value for name,value in code.items()):
            raise ValueError('PLAN pins do not match approved runtime commit')
        verify(runtime_root, attestation)
        verify(assets_root, code)
        adapter_root=Path(__file__).resolve().parents[3]
        binding=runner_binding()
        adapter_pins=binding['adapter_pins']
        self._rpc_lock=threading.RLock()
        self.metrics_history=[]
        self.adapter_pins=adapter_pins
        self.adapter_root=adapter_root
        self.runtime = runtime
        self.code = code
        self.runtime_root = str(Path(runtime_root).resolve())
        self.assets_root = str(Path(assets_root).resolve())
        self.process = subprocess.Popen([sys.executable, '-I', '-X', 'utf8', '-B', str(Path(__file__).with_name('worker.py'))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', env={**os.environ, 'PYTHONDONTWRITEBYTECODE':'1'})
        try:
            self._exchange(dict(op='initialize',runtime=runtime,runtime_root=self.runtime_root,assets_root=self.assets_root,code=code,attestation=attestation,adapter_pins=adapter_pins,adapter_root=str(Path(__file__).resolve().parents[3])))
            self.metrics_history[-1]['initialization_wall_seconds']=time.perf_counter()-initialization_started
        except BaseException:
            self.close()
            raise

    def _exchange(self, request):
        started=time.perf_counter()
        with self._rpc_lock:
            prior_count=len(self.metrics_history)
            try:return self._exchange_locked(request)
            finally:
                if len(self.metrics_history)>prior_count:self.metrics_history[-1]['rpc_wall_seconds']=time.perf_counter()-started

    def _exchange_locked(self, request):
        deadline=None if request.get('op')=='prepare' else 60
        if request.get('root'):
            root=Path(request['root'])
            manifest=read(root/'MANIFEST.json')
            peers=[s for s in manifest['sessions'] if s['runtime']==self.runtime and (request.get('session_id') is None or s['session_id']==request['session_id'])]
            if not peers:raise ValueError('Session outside worker runtime')
            # Preserve native read timeout plus connect bound and local teardown.
            # Multi-session preflight/resume can construct each real tokenizer.
            deadlines=[float(read(root/'sessions'/s['session_id']/'PLAN.json')['effective_controller']['transport']['timeout_seconds'])+10+60 for s in peers]
            if any(not 0<value<86400 for value in deadlines):raise ValueError('Invalid pinned transport timeout')
            deadline=sum(deadlines)
        if self.process.poll() is not None:
            raise RuntimeError('Worker stopped; no replacement admission authorized')
        self.process.stdin.write(json.dumps(request)+'\n')
        self.process.stdin.flush()
        output=queue.Queue(maxsize=1)
        def receive():
            try:output.put(self.process.stdout.readline())
            except Exception:output.put('')
        threading.Thread(target=receive,daemon=True).start()
        try:line=output.get(timeout=deadline)
        except queue.Empty:
            self.process.kill()
            self.process.wait()
            raise RuntimeError('Worker deadline exceeded; outcome UNKNOWN; resend forbidden')
        if not line:
            raise RuntimeError('Worker stopped with outcome UNKNOWN')
        result = json.loads(line)
        if result.get('metrics') is not None:self.metrics_history.append(dict(operation=request['op'],**result['metrics']))
        if not result.get('ok'):
            raise RuntimeError(result.get('error','Worker outcome UNKNOWN'))
        return result['result']

    def call(self, operation, root, session_id=None):
        started=time.perf_counter()
        with self._rpc_lock:
            prior_count=len(self.metrics_history)
            try:
                if operation not in ('preflight','execute','resume','status'):raise ValueError('Unsupported worker operation')
                verify(self.adapter_root,self.adapter_pins)
                verify(self.runtime_root,self.code)
                verify(self.assets_root,self.code)
                return self._exchange(dict(op=operation,root=str(Path(root).resolve()),session_id=session_id))
            finally:
                if len(self.metrics_history)>prior_count:self.metrics_history[-1]['caller_wall_seconds']=time.perf_counter()-started

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process.stdout.close()
        if self.process.stderr is not None:self.process.stderr.close()
"""One registry and three private persistent runtime processes."""
class Pilot:
    def __init__(self, root):
        self.root=Path(root).resolve(strict=True)
        if not (self.root/'registry.sqlite3').is_file():raise ValueError('Missing durable pilot registry')
        self.manifest=read(self.root/'MANIFEST.json')
        if self.manifest['physical_root']!=str(self.root):raise ValueError('Archived pilot cannot execute')
        sessions=self.manifest['sessions']
        if len(sessions)!=10 or {s['scope']['query_case_id'] for s in sessions}!=set(CASE_RUNTIME):raise ValueError('Pilot requires exact five paired query cases')
        for case,runtime in CASE_RUNTIME.items():
            peers=[s for s in sessions if s['scope']['query_case_id']==case]
            if len(peers)!=2 or {s['variant'] for s in peers}!={'BASELINE','CONTEXT'} or peers[0]['scope']!=peers[1]['scope'] or any(s.get('runtime')!=runtime for s in peers):raise ValueError('Pilot paired scope/runtime differs')
        self.workers={}
        try:
            for runtime in RUNTIMES:
                peers=[s for s in sessions if s['runtime']==runtime]
                pins=[read(self.root/'sessions'/s['session_id']/'PLAN.json')['manifest']['code'] for s in peers]
                if any(code!=pins[0] for code in pins):raise ValueError('Paired runtime PLAN pins differ')
                view=self.manifest['runtime_views'][runtime]
                self.workers[runtime]=Worker(view['executing_root'],view['assets_root'],runtime,pins[0])
        except BaseException:
            self.close()
            raise

    def preflight(self):
        rows=[]
        for runtime in RUNTIMES:
            result=self.workers[runtime].call('preflight',self.root)
            rows.extend(result['rows'])
        if len(rows)!=10:raise ValueError('Incomplete cross-runtime preflight')
        result=dict(schema='cm4-r32-multiworker-preflight-v1',rows=rows,manifest_sha256=hashlib.sha256((self.root/'MANIFEST.json').read_bytes()).hexdigest(),runtimes=list(RUNTIMES))
        self._write_once('PREFLIGHT.json',result)
        return result

    def _write_once(self,name,value):
        path=self.root/name
        if path.exists():
            if read(path)!=value:raise ValueError('Immutable artifact differs: '+name)
        else:
            with path.open('x',encoding='utf-8',newline='\n') as stream:
                json.dump(value,stream,sort_keys=True,allow_nan=False)
                stream.flush();os.fsync(stream.fileno())

    def seal(self):
        if self.manifest['profile']!='NATIVE':raise ValueError('Fixture cannot be operationally sealed')
        self.preflight()
        value=dict(manifest_sha256=hashlib.sha256((self.root/'MANIFEST.json').read_bytes()).hexdigest(),preflight_sha256=hashlib.sha256((self.root/'PREFLIGHT.json').read_bytes()).hexdigest(),physical_root=str(self.root))
        self._write_once('SEALED.json',value)
        return value

    def execute(self,session_id):
        session=next((s for s in self.manifest['sessions'] if s['session_id']==session_id),None)
        if session is None:raise ValueError('Session outside pilot')
        proof=read(self.root/'PREFLIGHT.json')
        if proof['manifest_sha256']!=hashlib.sha256((self.root/'MANIFEST.json').read_bytes()).hexdigest() or len(proof['rows'])!=10:raise ValueError('Missing complete preflight proof')
        return self.workers[session['runtime']].call('execute',self.root,session_id)

    def status(self):
        # Each native status already covers the shared registry and all sessions.
        return self.workers[RUNTIMES[0]].call('status',self.root)

    def resume(self):
        for runtime in RUNTIMES:self.workers[runtime].call('resume',self.root)
        return self.status()

    def close(self):
        for worker in self.workers.values():worker.close()
        self.workers.clear()
