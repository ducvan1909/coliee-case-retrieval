"""Measure controller setup/verification only; no Engine or request is started."""
import datetime,hashlib,json,subprocess,sys,tempfile,time,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
sys.addaudithook(life.deny_network)
b=Path(__file__).parent;root=Path(tempfile.gettempdir())/('r36b1-'+uuid.uuid4().hex[:8]);rows=[];original={}
def wrapped(name,fn):
 def invoke(*args,**kwargs):
  w=time.perf_counter();c=time.process_time()
  try:return fn(*args,**kwargs)
  finally:rows.append(dict(component=name,wall_seconds=time.perf_counter()-w,cpu_seconds=time.process_time()-c))
 return invoke
for name in ('owner','code_pins','sha'):
 original[name]=getattr(life,name);setattr(life,name,wrapped(name,original[name]))
w=time.perf_counter();life.prepare(root,Path('E:/Git/coliee-case-retrieval'));prepare=time.perf_counter()-w;rows.clear()
for index in range(3):
 start=len(rows);w=time.perf_counter();c=time.process_time();life.verify(root);rows.append(dict(component='verify_total',sample=index,wall_seconds=time.perf_counter()-w,cpu_seconds=time.process_time()-c))
for name,fn in original.items():setattr(life,name,fn)
startup=[]
for _ in range(3):
 w=time.perf_counter();child=subprocess.run([sys.executable,'-I','-B','-c','pass'],capture_output=True);assert child.returncode==0;startup.append(time.perf_counter()-w)
manifest=life.read(root/'FIXTURE_MANIFEST.json');value=dict(profile='R36B2_PARENT_ONLY_PRE_OPTIMIZATION',root=str(root),created_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),prepare_seconds=prepare,rows=rows,python_noop_process_wall_seconds=startup,immutable_input_bytes=sum((root/p).stat().st_size for p in manifest['inputs']),code_pins=manifest['code'],requests=0,engine_initializations=0,operational_ready=False,notes=['Wrapper spans are inclusive: sha calls are nested in code_pins and verify; do not sum.','Three verify samples use the same unchanged fresh fixture; OS cache effects are present.','Python noop process wall includes launcher and process teardown; pre-module startup cannot be separated here.','Unsealed fixture retained as profiling evidence only; no request or native Engine was initialized.'])
(b/'PARENT_PROFILE.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf8');print(json.dumps({k:value[k] for k in ('root','prepare_seconds','python_noop_process_wall_seconds','immutable_input_bytes')}));print('Verify samples',[r['wall_seconds'] for r in rows if r['component']=='verify_total'])
