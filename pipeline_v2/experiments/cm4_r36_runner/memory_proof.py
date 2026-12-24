"""Internal memory proof only. No wire/ledger fingerprint changes or deserialization."""
import hashlib,json
from collections import OrderedDict
from types import SimpleNamespace
DOMAIN=b'CM4_MEMORY_MERKLE_V2\x00'
MEMO_LIMIT=32*1024*1024
class UnsupportedShape(ValueError):pass
class CyclicProof(ValueError):pass
class Merkle:
 def __init__(self):self.active=set();self.memo=OrderedDict();self.memo_bytes=0
 def scalar(self,tag,raw):
  key=(tag,raw);hit=self.memo.get(key)
  if hit is not None:self.memo.move_to_end(key);return hit[0]
  value=hashlib.sha256(DOMAIN+tag+len(raw).to_bytes(8,'big')+raw).digest();cost=len(raw)+32+512
  if cost<=MEMO_LIMIT:
   while self.memo and (self.memo_bytes+cost>MEMO_LIMIT or len(self.memo)>=32768):_,(_,old)=self.memo.popitem(last=False);self.memo_bytes-=old
   self.memo[key]=(value,cost);self.memo_bytes+=cost
  return value
 def node(self,value):
  kind=type(value)
  if value is None:return self.scalar(b'N',b'')
  if kind is bool:return self.scalar(b'B',b'1' if value else b'0')
  if kind is int:return self.scalar(b'I',str(value).encode('ascii'))
  if kind is float:return self.scalar(b'F',json.dumps(value,separators=(',',':')).encode('ascii'))
  if kind is str:return self.scalar(b'S',value.encode('utf8','surrogatepass'))
  if kind not in (dict,list,tuple,set,SimpleNamespace):raise UnsupportedShape('Memory proof requires legacy shape support')
  identity=id(value)
  if identity in self.active:raise CyclicProof('Cyclic memory proof is unsupported')
  self.active.add(identity)
  try:
   if kind is SimpleNamespace:tag=b'O';children=[self.node(vars(value))];count=1
   elif kind is dict:
    tag=b'D';pairs=[(self.node(key),self.node(item)) for key,item in value.items()];keys=[key for key,_ in pairs]
    if len(set(keys))!=len(keys):raise UnsupportedShape('Ambiguous normalized dictionary keys')
    pairs.sort(key=lambda pair:pair[0]);children=[child for pair in pairs for child in pair];count=len(pairs)
   else:
    tag={list:b'L',tuple:b'T',set:b'E'}[kind];children=[self.node(item) for item in value];count=len(children)
    if kind is set:
     if len(set(children))!=len(children):raise UnsupportedShape('Ambiguous normalized set members')
     children.sort()
   digest=hashlib.sha256(DOMAIN+tag+count.to_bytes(8,'big'))
   for child in children:digest.update(child)
   return digest.digest()
  finally:self.active.remove(identity)
def proof(value,legacy):
 try:return 'cm4-memory-merkle-v2:'+Merkle().node(value).hex()
 except UnsupportedShape:
  try:return 'cm4-memory-legacy-v1:'+legacy(value)
  except RecursionError as exc:raise CyclicProof('Cyclic legacy memory proof is unsupported') from exc
