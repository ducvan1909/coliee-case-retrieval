"""Disposable one-session Engine cache. Durable ledger remains authoritative.
No safety check is skipped: full SparseSession.revalidate runs on every reuse.
"""
import contextlib,hashlib,json,sqlite3,os,time
from pathlib import Path

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def normalized(value):
 if isinstance(value,dict):
  pairs=[[normalized(k),normalized(v)] for k,v in value.items()]
  return ['dict',sorted(pairs,key=lambda item:json.dumps(item[0],sort_keys=True))]
 if isinstance(value,list):return ['list',[normalized(v) for v in value]]
 if isinstance(value,tuple):return ['tuple',[normalized(v) for v in value]]
 if isinstance(value,set):return ['set',sorted((normalized(v) for v in value),key=lambda v:json.dumps(v,sort_keys=True))]
 if value is None:return ['none']
 if type(value) in (str,int,float,bool):return [type(value).__name__,value]
 if hasattr(value,'__dict__'):return ['object',type(value).__module__,type(value).__qualname__,normalized(vars(value))]
 raise ValueError('Unsealable cache field '+type(value).__name__)
def fingerprint_reference(value):return hashlib.sha256(json.dumps(normalized(value),sort_keys=True,separators=(',',':')).encode()).hexdigest()
from .typed_fingerprint import fingerprint,equivalent
# These fields are bookkeeping or lazily materialized projections; they remain
# in the memory seal. Only full replay comparison excludes them because cold
# reconstruction has different generations and lazy-evaluation history.
ORACLE_EXCLUSIONS={'stats','depth','generation','projection_epoch','_identity','_snapshot','_guard_catalog_refs','_guard_fetched','_guard_delivered','_guard_assessments','_guard_assessments_dirty'}
def projection(engine,oracle=False):
 rt=engine._runtime;result={}
 for key,value in vars(rt).items():
  if key=='ledger' or (oracle and key in ORACLE_EXCLUSIONS):continue
  if key=='events':value=list(value)
  elif key=='state':value=vars(value) # full state; snapshot() is intentionally incomplete
  elif key=='hasher':value=value.copy().hexdigest()
  result[key]=value
 return result
def memory_seal(engine):
 caches={k:getattr(engine,k,None) for k in ('_observed_excerpts','_expansion_previews','_survey_previews','_generation_pending','_reply_metadata')}
 from .memory_proof import proof
 return proof(dict(runtime=projection(engine),caches=caches),fingerprint)
def inventory(root):
 result={}
 for path in Path(root).rglob('*'):
  if not path.is_file():continue
  st=path.stat()
  if not st.st_ino:raise ValueError('WARM_ASSET_FILE_IDENTITY_UNAVAILABLE')
  result[path.relative_to(root).as_posix()]=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns]
 return result
ASSET_ROOTS=(Path('E:/r3b/as638').resolve(),Path('E:/r3b/asa25').resolve())
def retained_backings(cache):
 """Closed native handle inventory for the two pinned runtime implementations.
 Full corpus/source/index validation still runs every reuse. This inventory only
 prevents keeping stale SQLite/mmap handles after atomic pathname replacement.
 """
 import numpy as np
 def require(ok,reason):
  if not ok:raise ValueError(reason)
 require(Path(cache.asset_root).resolve() in ASSET_ROOTS,'WARM_UNSUPPORTED_ASSET_ROOT')
 require(type(cache.lexical).__module__=='pipeline_v2.sparse_bm25.index' and type(cache.lexical).__name__=='SparseSession','WARM_UNSUPPORTED_SPARSE_CLASS')
 reader=cache.lexical.reader
 require(type(reader).__module__=='pipeline_v2.sparse_bm25.index' and type(reader).__name__=='SparseBM25','WARM_UNSUPPORTED_READER_CLASS')
 require(type(cache.sources).__module__=='pipeline_v2.full_search.source_tools' and type(cache.sources).__name__=='SourceToolsSession' and cache.sources.snapshot is cache.lexical and cache.sources.owns_snapshot is False,'WARM_UNSUPPORTED_SOURCE_BACKINGS')
 require(type(cache.tools).__module__=='pipeline_v2.experiments.context_manager_v2.query_options' and type(cache.tools).__name__=='MapFirstQueryTools','WARM_UNSUPPORTED_QUERY_TOOLS')
 require(cache.hybrid is not None and cache.hybrid.session is None,'WARM_UNSUPPORTED_HYBRID_SESSION')
 databases=list(reader.db.execute('PRAGMA database_list'));database=Path(reader.database).resolve()
 require(len(databases)==1 and databases[0][1]=='main' and Path(databases[0][2]).resolve()==database,'WARM_UNSUPPORTED_SQLITE_ATTACHMENTS')
 require(str(reader.db.execute('PRAGMA journal_mode').fetchone()[0]).lower()!='wal' and not Path(str(database)+'-wal').exists() and not Path(str(database)+'-journal').exists(),'WARM_UNSUPPORTED_RETAINED_WAL_OR_JOURNAL')
 require(set(reader.channels)=={'case','passage'},'WARM_UNSUPPORTED_SPARSE_CHANNELS')
 require(database==(Path(cache.lexical.directory)/'lexical.sqlite3').resolve() and Path(reader.directory).resolve()==Path(cache.lexical.index_dir).resolve(),'WARM_BACKING_DIRECTORY_BINDING_DIFFERS')
 paths=[database]
 for kind,channel in reader.channels.items():
  for key,suffix in (('indices','indices'),('values','values'),('offsets','indptr'),('cases','cases')):
   array=channel[key];require(type(array) is np.memmap and getattr(array,'filename',None) is not None and getattr(array,'_mmap',None) is not None and not array._mmap.closed,'WARM_UNSUPPORTED_ARRAY_BACKING');expected=(Path(reader.directory)/(kind+'.'+suffix+'.npy')).resolve();require(Path(array.filename).resolve()==expected,'WARM_MEMMAP_SLOT_BINDING_DIFFERS');paths.append(expected)
 require(len(paths)==9 and len(set(paths))==9,'WARM_RETAINED_BACKING_COUNT_DIFFERS')
 result={}
 for path in paths:
  require(path.is_relative_to(Path(cache.asset_root).resolve()) and path.is_file() and not path.is_symlink(),'WARM_BACKING_OUTSIDE_PINNED_ASSETS')
  stat=path.stat();require(bool(stat.st_ino),'WARM_BACKING_IDENTITY_UNAVAILABLE');result[str(path)]=[stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns]
 return result
class AssetIdentityChanged(ValueError):pass
class SessionCache:
 def __init__(self):self.cm=None;self.engine=None;self.transport=None;self.lexical=None;self.binding=None;self.seal=None;self.db_hash=None;self.uses=0;self.asset_root=None;self.asset_inventory=None;self.raw_rows=[];self.sources=None;self.tools=None;self.source_class=None;self.tools_class=None;self.tools_args=None;self.tools_kwargs=None;self.hybrid=None;self.metrics={};self.last_cache_hit=False;self.last_miss_reason=None
 def measured(self,label,fn,*args,**kwargs):
  wall=time.perf_counter();cpu=time.process_time()
  try:return fn(*args,**kwargs)
  finally:
   row=self.metrics.setdefault(label,dict(calls=0,inclusive_wall_seconds=0.,inclusive_cpu_seconds=0.));row['calls']+=1;row['inclusive_wall_seconds']+=time.perf_counter()-wall;row['inclusive_cpu_seconds']+=time.process_time()-cpu
 def measured_proof(self,label):
  value=self.measured(label,memory_seal,self.engine)
  if value.startswith('cm4-memory-merkle-v2:'):route='v2'
  elif value.startswith('cm4-memory-legacy-v1:'):route='legacy_v1'
  else:raise ValueError('Unknown memory proof route')
  # Numeric observer marker only, not a measured duration.
  marker=self.metrics.setdefault('memory_proof_route.'+route,dict(calls=0,inclusive_wall_seconds=0.,inclusive_cpu_seconds=0.));marker['calls']+=1
  return value
 def backing_inventory(self):return retained_backings(self)
 def validate(self):
  if self.measured_proof('memory_seal.before')!=self.seal:raise ValueError('WARM_CACHE_INTEGRITY_MISMATCH')
  path=self.engine.directory/'events.sqlite3'
  if self.measured('ledger_hash.before',sha,path)!=self.db_hash:raise ValueError('WARM_DURABLE_LEDGER_CHANGED')
  if self.measured('retained_backing_identity',self.backing_inventory)!=self.asset_inventory:raise AssetIdentityChanged('WARM_ASSET_IDENTITY_CHANGED')
  self.measured('asset_full_revalidation',self.lexical.revalidate) # full native corpus/index/source seals and code checks
  if self.source_class is not None:
   fresh_sources=self.measured('source_full_validation',self.source_class,self.asset_root,snapshot=self.lexical)
   try:
    args=list(self.tools_args);args[0]=fresh_sources;fresh_tools=self.measured('query_tools_reconstruction',self.tools_class,*args,**self.tools_kwargs);_,whole=self.measured('query_source_validation',fresh_tools.query_start)
    if whole.source_hash!=self.expected_source or fresh_tools.fingerprint!=self.tools.fingerprint:raise ValueError('WARM_QUERY_TOOLS_SOURCE_DRIFT')
   finally:fresh_sources.close()
   self.sources.cache.clear()
  if self.measured('retained_backing_identity',self.backing_inventory)!=self.asset_inventory:raise AssetIdentityChanged('WARM_ASSET_CHANGED_DURING_VALIDATION')
 def checkpoint(self):
  rt=self.engine._runtime;oracle=type(rt)(rt.ledger);oracle.sync()
  class Box:pass
  box=Box();box._runtime=oracle
  if not equivalent(projection(box,oracle=True),projection(self.engine,oracle=True)):raise ValueError('WARM_FULL_REPLAY_ORACLE_MISMATCH')
 def seal_current(self):
  self.engine._events() # consume any continuous native committed suffix first
  path=self.engine.directory/'events.sqlite3';db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
  try:rows=list(db.execute('SELECT seq,record FROM events ORDER BY seq'))
  finally:db.close()
  if rows[:len(self.raw_rows)]!=self.raw_rows:raise ValueError('WARM_OLD_LEDGER_PREFIX_MODIFIED')
  if [row[0] for row in rows]!=list(range(1,len(rows)+1)):raise ValueError('WARM_LEDGER_SEQUENCE_DISCONTINUOUS')
  actual=[dict(seq=n,**json.loads(body)) for n,body in rows[len(self.raw_rows):]]
  cached=list(self.engine._runtime.events)
  if len(cached)!=len(rows) or actual!=cached[len(self.raw_rows):]:raise ValueError('WARM_LEDGER_SUFFIX_PROJECTION_DIFFERS')
  self.raw_rows=rows
  self.measured('full_replay_oracle',self.checkpoint) if self.uses%3==0 else None
  self.seal=self.measured_proof('memory_seal.after');self.db_hash=self.measured('ledger_hash.after',sha,self.engine.directory/'events.sqlite3')
 @contextlib.contextmanager
 def open(self,factory,*args):
  self.metrics={};self.last_cache_hit=False;self.last_miss_reason='INITIAL_BUILD' if self.engine is None else None
  binding=fingerprint([str(x) if isinstance(x,Path) else x for x in args])
  if self.engine is None:
   self.asset_root=Path(args[0]);self.expected_source=args[2]['source_sha256'];self.binding=binding
   original=factory.live.SparseSession;source_class=factory.live.SourceToolsSession;tools_class=factory.live.MapFirstQueryTools
   self.source_class=source_class;self.tools_class=tools_class
   hybrid_class=factory.live.HybridSearch;hybrid_init=hybrid_class.__init__
   def capture_hybrid(obj,*a,**kw):self.hybrid=obj;hybrid_init(obj,*a,**kw)
   hybrid_class.__init__=capture_hybrid
   def capture(*a,**kw):self.lexical=original(*a,**kw);return self.lexical
   def capture_sources(*a,**kw):self.sources=source_class(*a,**kw);return self.sources
   def capture_tools(*a,**kw):self.tools_args=a;self.tools_kwargs=kw;self.tools=tools_class(*a,**kw);return self.tools
   factory.live.SparseSession=capture;factory.live.SourceToolsSession=capture_sources;factory.live.MapFirstQueryTools=capture_tools
   try:self.cm=factory.build(*args);self.engine,self.transport=self.cm.__enter__()
   finally:factory.live.SparseSession=original;factory.live.SourceToolsSession=source_class;factory.live.MapFirstQueryTools=tools_class;hybrid_class.__init__=hybrid_init
   self.asset_inventory=self.measured('retained_backing_identity',self.backing_inventory);cache_hit=False
  else:
   if binding!=self.binding:raise ValueError('WARM_SESSION_BINDING_CHANGED')
   try:self.measured('warm_validation.total',self.validate)
   except AssetIdentityChanged:
    failed_metrics=self.metrics
    self.close()
    with self.open(factory,*args) as pair:
     self.last_miss_reason='ASSET_BACKING_IDENTITY_CHANGED'
     for label,row in failed_metrics.items():
      target=self.metrics.setdefault(label,dict(calls=0,inclusive_wall_seconds=0.,inclusive_cpu_seconds=0.))
      for key,value in row.items():target[key]+=value
     yield pair
    return
   cache_hit=True;self.last_cache_hit=True
   # Match a fresh constructor's transient action-local caches; retain only
   # verified durable RuntimeSnapshot plus immutable asset-derived objects.
   for name,empty in (('_observed_excerpts',[]),('_expansion_previews',{}),('_survey_previews',{}),('_reply_metadata',{})):
    if hasattr(self.engine,name):setattr(self.engine,name,empty)
  self.uses+=1
  try:yield self.engine,self.transport
  finally:self.measured('cache_seal_persist.total',self.seal_current)
 def close(self):
  if self.cm is not None:
   self.cm.__exit__(None,None,None);self.cm=None;self.engine=None;self.transport=None;self.lexical=None;self.raw_rows=[]
