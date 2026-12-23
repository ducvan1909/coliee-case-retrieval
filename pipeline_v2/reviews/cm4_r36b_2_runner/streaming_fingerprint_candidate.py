"""Review-only streaming candidate: exact current normalized JSON bytes, bounded buffer.
No fields are omitted. This is not enabled in the runner until independently tested.
"""
import hashlib,json
from collections import OrderedDict

def fingerprint(value):
 digest=hashlib.sha256();buffer=bytearray();cache=OrderedDict();cache_bytes=0;sort_cache=OrderedDict()
 scalar_prefix={str:b'["str",',int:b'["int",',float:b'["float",',bool:b'["bool",'}
 sequence_prefix={list:b'["list",[',tuple:b'["tuple",[',set:b'["set",['}
 def put(data):
  if len(buffer)+len(data)>65536:
   digest.update(buffer);buffer.clear()
  if len(data)>65536:digest.update(data)
  else:buffer.extend(data)
 def raw(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
 def literal(v):
  nonlocal cache_bytes
  if isinstance(v,str) and len(v)<=1048576:
   encoded=cache.get(v)
   if encoded is None:
    encoded=raw(v)
    while cache and cache_bytes+len(encoded)>8388608:
     _,removed=cache.popitem(last=False);cache_bytes-=len(removed)
    
    if len(encoded)<=8388608:cache[v]=encoded;cache_bytes+=len(encoded)
   else:cache.move_to_end(v)
   return encoded
  return raw(v)
 def key(v):
  if type(v) is str:
   result=sort_cache.get(v)
   if result is None:
    result=json.dumps(['str',v],sort_keys=True)
    if len(sort_cache)>=4096:sort_cache.popitem(last=False)
    sort_cache[v]=result
   else:sort_cache.move_to_end(v)
   return result
  return json.dumps(materialize_key(v),sort_keys=True)
 def visit(v):
  if isinstance(v,dict):
   put(b'["dict",[')
   for i,(k,w) in enumerate(sorted(v.items(),key=lambda pair:key(pair[0]))):
    if i:put(b',')
    put(b'[');visit(k);put(b',');visit(w);put(b']')
   put(b']]')
  elif isinstance(v,(list,tuple,set)):
   put(sequence_prefix[list if isinstance(v,list) else tuple if isinstance(v,tuple) else set])
   values=sorted(v,key=key) if isinstance(v,set) else v
   for i,w in enumerate(values):
    if i:put(b',')
    visit(w)
   put(b']]')
  elif v is None:put(b'["none"]')
  elif type(v) in (str,int,float,bool):put(scalar_prefix[type(v)]);put(literal(v));put(b']')
  elif hasattr(v,'__dict__'):
   put(b'["object",');put(literal(type(v).__module__));put(b',');put(literal(type(v).__qualname__));put(b',');visit(vars(v));put(b']')
  else:raise ValueError('Unsealable cache field '+type(v).__name__)
 def materialize_key(v):
  if isinstance(v,dict):return ['dict',sorted([[materialize_key(k),materialize_key(w)] for k,w in v.items()],key=lambda pair:json.dumps(pair[0],sort_keys=True))]
  if isinstance(v,(list,tuple,set)):
   tag='list' if isinstance(v,list) else 'tuple' if isinstance(v,tuple) else 'set';values=[materialize_key(w) for w in v]
   return [tag,sorted(values,key=lambda w:json.dumps(w,sort_keys=True)) if isinstance(v,set) else values]
  if v is None:return ['none']
  if type(v) in (str,int,float,bool):return [type(v).__name__,v]
  if hasattr(v,'__dict__'):return ['object',type(v).__module__,type(v).__qualname__,materialize_key(vars(v))]
  raise ValueError('Unsealable cache field '+type(v).__name__)
 visit(value);digest.update(buffer);return digest.hexdigest()
