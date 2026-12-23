"""Disposable one-session Engine cache. Durable ledger remains authoritative.
No safety check is skipped: full SparseSession.revalidate runs on every reuse.
"""
import contextlib,hashlib,json,sqlite3,os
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
def fingerprint(value):return hashlib.sha256(json.dumps(normalized(value),sort_keys=True,separators=(',',':')).encode()).hexdigest()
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
 return fingerprint(dict(runtime=projection(engine),caches=caches))
def inventory(root):
 result={}
 for path in Path(root).rglob('*'):
  if not path.is_file():continue
  st=path.stat()
  if not st.st_ino:raise ValueError('WARM_ASSET_FILE_IDENTITY_UNAVAILABLE')
  result[path.relative_to(root).as_posix()]=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns]
 return result
class AssetIdentityChanged(ValueError):pass
class SessionCache:
 def __init__(self):self.cm=None;self.engine=None;self.transport=None;self.lexical=None;self.binding=None;self.seal=None;self.db_hash=None;self.uses=0;self.asset_root=None;self.asset_inventory=None;self.raw_rows=[];self.sources=None;self.tools=None;self.source_class=None;self.tools_class=None;self.tools_args=None;self.tools_kwargs=None
 def validate(self):
  if memory_seal(self.engine)!=self.seal:raise ValueError('WARM_CACHE_INTEGRITY_MISMATCH')
  path=self.engine.directory/'events.sqlite3'
  if sha(path)!=self.db_hash:raise ValueError('WARM_DURABLE_LEDGER_CHANGED')
  if inventory(self.asset_root)!=self.asset_inventory:raise AssetIdentityChanged('WARM_ASSET_IDENTITY_CHANGED')
  self.lexical.revalidate() # full native corpus/index/source seals and code checks
  if self.source_class is not None:
   fresh_sources=self.source_class(self.asset_root,snapshot=self.lexical)
   try:
    args=list(self.tools_args);args[0]=fresh_sources;fresh_tools=self.tools_class(*args,**self.tools_kwargs);_,whole=fresh_tools.query_start()
    if whole.source_hash!=self.expected_source or fresh_tools.fingerprint!=self.tools.fingerprint:raise ValueError('WARM_QUERY_TOOLS_SOURCE_DRIFT')
   finally:fresh_sources.close()
   self.sources.cache.clear()
  if inventory(self.asset_root)!=self.asset_inventory:raise AssetIdentityChanged('WARM_ASSET_CHANGED_DURING_VALIDATION')
 def checkpoint(self):
  rt=self.engine._runtime;oracle=type(rt)(rt.ledger);oracle.sync()
  class Box:pass
  box=Box();box._runtime=oracle
  if fingerprint(projection(box,oracle=True))!=fingerprint(projection(self.engine,oracle=True)):raise ValueError('WARM_FULL_REPLAY_ORACLE_MISMATCH')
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
  self.checkpoint() if self.uses%3==0 else None
  self.seal=memory_seal(self.engine);self.db_hash=sha(self.engine.directory/'events.sqlite3')
 @contextlib.contextmanager
 def open(self,factory,*args):
  binding=fingerprint([str(x) if isinstance(x,Path) else x for x in args])
  if self.engine is None:
   self.asset_root=Path(args[0]);self.expected_source=args[2]['source_sha256'];self.binding=binding
   original=factory.live.SparseSession;source_class=factory.live.SourceToolsSession;tools_class=factory.live.MapFirstQueryTools
   self.source_class=source_class;self.tools_class=tools_class
   def capture(*a,**kw):self.lexical=original(*a,**kw);return self.lexical
   def capture_sources(*a,**kw):self.sources=source_class(*a,**kw);return self.sources
   def capture_tools(*a,**kw):self.tools_args=a;self.tools_kwargs=kw;self.tools=tools_class(*a,**kw);return self.tools
   factory.live.SparseSession=capture;factory.live.SourceToolsSession=capture_sources;factory.live.MapFirstQueryTools=capture_tools
   try:self.cm=factory.build(*args);self.engine,self.transport=self.cm.__enter__()
   finally:factory.live.SparseSession=original;factory.live.SourceToolsSession=source_class;factory.live.MapFirstQueryTools=tools_class
   self.asset_inventory=inventory(self.asset_root);cache_hit=False
  else:
   if binding!=self.binding:raise ValueError('WARM_SESSION_BINDING_CHANGED')
   try:self.validate()
   except AssetIdentityChanged:
    self.close()
    with self.open(factory,*args) as pair:yield pair
    return
   cache_hit=True
   # Match a fresh constructor's transient action-local caches; retain only
   # verified durable RuntimeSnapshot plus immutable asset-derived objects.
   for name,empty in (('_observed_excerpts',[]),('_expansion_previews',{}),('_survey_previews',{}),('_reply_metadata',{})):
    if hasattr(self.engine,name):setattr(self.engine,name,empty)
  self.uses+=1
  try:yield self.engine,self.transport
  finally:self.seal_current()
 def close(self):
  if self.cm is not None:
   self.cm.__exit__(None,None,None);self.cm=None;self.engine=None;self.transport=None;self.lexical=None;self.raw_rows=[]
