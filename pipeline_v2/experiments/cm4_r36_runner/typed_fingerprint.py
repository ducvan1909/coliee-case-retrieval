"""Exact streaming encoding of the typed cache proof (v1 byte contract).
All fields and type tags match session_cache.normalized + compact sorted JSON.
Buffers are bounded to64KiB; immutable string literals memoized per invocation
within8MiB. Mutable objects are always traversed; no identity-only cache.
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


def equivalent(left,right):
 """Exact full typed-proof equality without serializing ordinary JSON trees.
 Unusual keys/values retain the same fingerprint fallback. No mutable identity
 shortcut is used, and no projection field is excluded by this comparator.
 """
 if type(left) is dict and type(right) is dict and all(type(k) is str for k in left) and all(type(k) is str for k in right):
  return left.keys()==right.keys() and all(equivalent(left[k],right[k]) for k in left)
 if isinstance(left,(list,tuple)) and isinstance(right,(list,tuple)):
  if isinstance(left,list)!=isinstance(right,list):return False
  return len(left)==len(right) and all(equivalent(a,b) for a,b in zip(left,right))
 if type(left) in (str,int,bool,type(None)) and type(right) in (str,int,bool,type(None)):
  return type(left) is type(right) and left==right
 if type(left) is float and type(right) is float:return json.dumps(left)==json.dumps(right)
 if isinstance(left,set) and isinstance(right,set) and all(type(v) is str for v in left) and all(type(v) is str for v in right):return left==right
 # String subclasses are typed objects in the proof, never plain strings.
 if not isinstance(left,(str,dict,list,tuple,set)) and not isinstance(right,(str,dict,list,tuple,set)) and hasattr(left,'__dict__') and hasattr(right,'__dict__'):
  return type(left).__module__==type(right).__module__ and type(left).__qualname__==type(right).__qualname__ and equivalent(vars(left),vars(right))
 return fingerprint(left)==fingerprint(right)
