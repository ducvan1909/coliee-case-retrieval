"""Optional offline component timings; wrappers preserve results and exceptions.
Inclusive values nest and MUST NOT be summed. Exclusive subtracts measured children
only; uninstrumented work remains with its measured parent. Main thread only.
"""
import contextlib, functools, inspect, time, sys, hashlib
from pathlib import Path

class Profiler:
 def __init__(self):
  self.rows={};self.stack=[];self.patches=[];self.started=(time.perf_counter(),time.process_time())
 @contextlib.contextmanager
 def measure(self,label):
  begin=(time.perf_counter(),time.process_time());node=[label,0.0,0.0];self.stack.append(node)
  try:yield
  finally:
   wall=time.perf_counter()-begin[0];cpu=time.process_time()-begin[1];self.stack.pop()
   row=self.rows.setdefault(label,dict(calls=0,inclusive_wall_seconds=0.,inclusive_cpu_seconds=0.,exclusive_wall_seconds=0.,exclusive_cpu_seconds=0.))
   row['calls']+=1;row['inclusive_wall_seconds']+=wall;row['inclusive_cpu_seconds']+=cpu;row['exclusive_wall_seconds']+=max(0.,wall-node[1]);row['exclusive_cpu_seconds']+=max(0.,cpu-node[2])
   if self.stack:self.stack[-1][1]+=wall;self.stack[-1][2]+=cpu
 def wrap(self,owner,name,label,context_manager=False):
  raw=inspect.getattr_static(owner,name,None)
  if raw is None:return False
  fn=getattr(owner,name)
  if isinstance(raw,classmethod):return False
  if context_manager:
   @functools.wraps(fn)
   @contextlib.contextmanager
   def wrapped(*args,**kwargs):
    cm=fn(*args,**kwargs)
    with self.measure(label+'.enter'):value=cm.__enter__()
    try:yield value
    except BaseException:
     import sys
     with self.measure(label+'.exit'):
      if not cm.__exit__(*sys.exc_info()):raise
    else:
     with self.measure(label+'.exit'):cm.__exit__(None,None,None)
  else:
   @functools.wraps(fn)
   def wrapped(*args,**kwargs):
    with self.measure(label):return fn(*args,**kwargs)
  self.patches.append((owner,name,raw));setattr(owner,name,staticmethod(wrapped) if isinstance(raw,staticmethod) else wrapped);return True
 def close(self):
  for owner,name,raw in reversed(self.patches):setattr(owner,name,raw)
  self.patches=[]
 def snapshot(self):
  return dict(profiler_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),version='R36B2_COMPONENT_PROFILE_V2',clock='perf_counter + process_time (current process, all threads CPU)',mode='selected wrappers; optional; instrumentation overhead included',nesting='Inclusive nested labels MUST NOT be summed; exclusive subtracts measured child spans only',components=self.rows,total_since_profiler_start_wall_seconds=time.perf_counter()-self.started[0],total_since_profiler_start_cpu_seconds=time.process_time()-self.started[1],unknown={'parent':'Measured by controller separately','process_start_before_module':'UNKNOWN: parent launch timestamp not supplied','uninstrumented_native_work':'Included in nearest parent exclusive; not separately attributed','profiler_overhead':'UNKNOWN until matched unprofiled sample; wrapper calls are sum of component calls','final_output_persist_and_process_exit':'UNKNOWN: profile snapshot precedes output persist/process exit'})

def install_native(prof,native_factory,native,Ledger,RunState):
 """Instrument exact imported native objects without modifying source or contracts."""
 prof.wrap(native_factory,'build','native_factory.build',context_manager=True)
 for name in ('verify_runtime_code','durable_api_transport'):prof.wrap(native_factory,name,'native_factory.'+name)
 for cls,label,names in ((Ledger,'ledger',('read','_read','read_after','append')),(RunState,'RunState',('__init__','apply','usage')),(native_factory.Engine,'Engine',('__init__','_events','state','context','prepare','reply','advance','_fit_review_payload','_fit_review_packet','_fit_model_survey_read')),(native_factory.InputPolicy,'InputPolicy',('__init__','prepare'))):
  for name in names:prof.wrap(cls,name,label+'.'+name)
 for name in ('publish','_commit'):prof.wrap(native,name,'native.'+name)
 for name in ('SparseSession','SourceToolsSession','HybridSearch','MapFirstQueryTools'):
  cls=getattr(native_factory.live,name,None)
  if cls is not None:
   for method in ('__init__','close','query_start'):prof.wrap(cls,method,name+'.'+method)
 sparse=sys.modules[native_factory.live.SparseSession.__module__]
 prof.wrap(sparse,'load_plan','SparseSession.load_plan')
 prof.wrap(sparse.SparseBM25,'__init__','SparseBM25.__init__')
 prof.wrap(sparse,'file_digest','sparse.file_digest')
 full=sys.modules.get('pipeline_v2.full_corpus.runner')
 if full is not None:
  for name in ('file_digest','validate_seal','implementation','Corpus','LexicalIndex'):
   obj=getattr(full,name,None)
   if isinstance(obj,type):prof.wrap(obj,'__init__','full.'+name+'.__init__')
   elif callable(obj):prof.wrap(full,name,'full.'+name)
 # Transport counter lives behind the native transport factory; instrument its
 # concrete class in worker after build so tokenizer calls during prepare count.
 return prof
