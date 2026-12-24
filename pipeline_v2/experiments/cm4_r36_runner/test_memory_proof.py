"""Lightweight proof coverage; no native Engine, network or benchmark workload."""
import copy,hashlib,math,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from . import memory_proof as mp,session_cache as sc

class LegacyObject:
 def __init__(self):self.payload={'candidate_case':'candidate.txt','grant':{'read':True}}
 def __reduce__(self):raise AssertionError('Serialization hook must not run')
 def __getstate__(self):raise AssertionError('Serialization hook must not run')
class ListSubclass(list):pass
class DictSubclass(dict):pass

class MemoryProofTests(unittest.TestCase):
 def proof(self,value):return mp.proof(value,sc.fingerprint)
 def engine(self):
  runtime=SimpleNamespace(events=[{'kind':'source','payload':{'text':'evidence'}}],state=SimpleNamespace(current_records={'candidate.txt':{'verdict':'PENDING'}},in_flight={},pending_action=None,last_receipt={'tokens':1}),context={'target':'candidate.txt'},hasher=hashlib.sha256(),navigation_received={('query','need'):{'span'}},_guard_delivered={'span':True})
  return SimpleNamespace(_runtime=runtime,_observed_excerpts=[{'ref':'span'}],_expansion_previews={},_survey_previews={},_generation_pending=None,_reply_metadata={})
 def test_supported_values_are_versioned_and_stable(self):
  for value in [None,False,True,0,-1,1.0,-0.0,float('nan'),float('inf'),'',{'x':[1,False,None]},(1,'x'),{1,'x'},SimpleNamespace(x=1)]:
   with self.subTest(type=type(value).__name__):
    result=self.proof(value);self.assertTrue(result.startswith('cm4-memory-merkle-v2:'));self.assertEqual(result,self.proof(value))
 def test_type_distinctions(self):
  for left,right in [(1,True),(1,1.0),(0.0,-0.0),([1],(1,)),([1],{1}),({1:'x'},{'1':'x'}),({True:'x'},{1:'x'}),({('q',1):'x'},{"('q', 1)":'x'}),(SimpleNamespace(x=1),{'x':1})]:
   with self.subTest(left=type(left).__name__,right=type(right).__name__):self.assertNotEqual(self.proof(left),self.proof(right))
 def test_canonical_order_and_alias_topology(self):
  shared={'spans':['one','two'],'grants':{'read':True,'cite':False}}
  left={'first':shared,'second':shared,'members':{'alpha','beta'}}
  right={'members':{'beta','alpha'},'second':copy.deepcopy(shared),'first':copy.deepcopy(shared)}
  self.assertEqual(self.proof(left),self.proof(right))
 def test_all_nested_mutations_detected_by_legacy_are_detected(self):
  original={'query_case':'query.txt','candidate_case':'candidate.txt','need':{'id':'need','scope':('q','sq')},'evidence':[{'span':(1,5),'text':'abcd'}],'grants':{'read':{'r'},'cite':set()},'tokens':{'in':1,'out':0},'verdict':'PENDING'}
  changes=[lambda x:x.update(query_case='other.txt'),lambda x:x.update(candidate_case='other.txt'),lambda x:x['need'].update(id='other'),lambda x:x['need'].update(scope=('q','other')),lambda x:x['evidence'][0].update(span=(2,6)),lambda x:x['evidence'][0].update(text='abce'),lambda x:x['grants']['read'].add('other'),lambda x:x['grants']['cite'].add('r'),lambda x:x['tokens'].update(out=1),lambda x:x.update(verdict='CONCLUDED')]
  for index,change in enumerate(changes):
   value=copy.deepcopy(original);change(value)
   with self.subTest(index=index):self.assertNotEqual(sc.fingerprint(original),sc.fingerprint(value));self.assertNotEqual(self.proof(original),self.proof(value))
 def test_same_mutable_identity_is_walked_on_each_use(self):
  value={'nested':[{'span':'one'}]};worker=mp.Merkle();before=worker.node(value);value['nested'][0]['span']='two';self.assertNotEqual(before,worker.node(value))
  before=self.proof(value);value['nested'][0]['span']='three';self.assertNotEqual(before,self.proof(value))
 def test_no_memo_survives_public_proof_invocation(self):
  instances=[];original=mp.Merkle
  class Tracking(original):
   def __init__(self):super().__init__();instances.append(self)
  with patch.object(mp,'Merkle',Tracking):self.proof({'x':'same'});self.proof({'x':'same'})
  self.assertEqual(len(instances),2);self.assertIsNot(instances[0].memo,instances[1].memo)
 def test_scalar_memo_bounded_and_eviction_preserves_proof(self):
  value=[str(i)*20 for i in range(100)]*2;before=self.proof(value)
  with patch.object(mp,'MEMO_LIMIT',4096):
   worker=mp.Merkle();worker.node(value);self.assertLessEqual(worker.memo_bytes,4096);self.assertEqual(before,self.proof(value))
 def test_unicode_surrogates_and_embedded_boundaries(self):
  values=['query case','candidate case','\u00e1n','\u4e2d','\ud800','\udfff','x\x00y','\\u00e1','L:1','']
  self.assertEqual(len({self.proof(v) for v in values}),len(values))
 def test_unsupported_objects_use_full_legacy_without_hooks(self):
  for value in [LegacyObject(),ListSubclass([1,2]),DictSubclass(x={'cite':True})]:
   before=self.proof(value);self.assertEqual(before,'cm4-memory-legacy-v1:'+sc.fingerprint(value))
   if isinstance(value,LegacyObject):value.payload['grant']['cite']=True
   elif isinstance(value,list):value.append(3)
   else:value['x']['cite']=False
   self.assertNotEqual(before,self.proof(value))
 def test_duplicate_nan_typed_keys_fall_back_preserving_mutation(self):
  a,b=float('nan'),float('nan');value={a:'first',b:'second'};before=self.proof(value)
  self.assertTrue(before.startswith('cm4-memory-legacy-v1:'));old=sc.fingerprint(value);value[a],value[b]=value[b],value[a]
  self.assertNotEqual(old,sc.fingerprint(value));self.assertNotEqual(before,self.proof(value))
 def test_nan_tuple_keys_and_duplicate_set_members_fall_back(self):
  a,b=float('nan'),float('nan')
  for value in [{('q',a):1,('q',b):2},{a,b}]:self.assertTrue(self.proof(value).startswith('cm4-memory-legacy-v1:'))
 def test_cycles_fail_closed(self):
  value=[];value.append(value)
  with self.assertRaises(mp.CyclicProof):self.proof(value)
  value=LegacyObject();value.payload=value
  with self.assertRaises(mp.CyclicProof):self.proof(value)
 def test_runtime_and_all_five_engine_caches_covered(self):
  for field in ['events','state','context','navigation_received','_guard_delivered']:
   engine=self.engine();before=sc.memory_seal(engine)
   if field=='state':engine._runtime.state.current_records['candidate.txt']['verdict']='CONCLUDED'
   elif field=='events':engine._runtime.events[0]['payload']['text']='changed'
   elif field=='context':engine._runtime.context['target']='other.txt'
   elif field=='navigation_received':engine._runtime.navigation_received[('query','need')].add('new')
   else:engine._runtime._guard_delivered['span']=False
   self.assertNotEqual(before,sc.memory_seal(engine),field)
  for field in ['_observed_excerpts','_expansion_previews','_survey_previews','_generation_pending','_reply_metadata']:
   engine=self.engine();before=sc.memory_seal(engine);setattr(engine,field,{'tampered':True});self.assertNotEqual(before,sc.memory_seal(engine),field)
 def test_oracle_exclusions_still_in_memory_proof(self):
  for field in sc.ORACLE_EXCLUSIONS:
   engine=self.engine();setattr(engine._runtime,field,{'before':1});before=sc.memory_seal(engine);setattr(engine._runtime,field,{'after':2});self.assertNotEqual(before,sc.memory_seal(engine),field)
 def test_proof_route_change_blocks_before_yield_without_reseal(self):
  engine=self.engine();cache=sc.SessionCache();cache.engine=engine;cache.seal=sc.memory_seal(engine);saved=cache.seal;args=('asset-root',);cache.binding=sc.fingerprint(list(args));engine._runtime.added=LegacyObject();effect=Mock()
  with self.assertRaisesRegex(ValueError,'WARM_CACHE_INTEGRITY_MISMATCH'):
   with cache.open(None,*args):effect()
  effect.assert_not_called();self.assertEqual(cache.seal,saved)
 def test_route_markers_are_observations_not_extra_timing(self):
  for fallback in (False,True):
   cache=sc.SessionCache();cache.engine=self.engine()
   if fallback:cache.engine._runtime.extra=LegacyObject()
   value=cache.measured_proof('memory_seal.before')
   route='legacy_v1' if fallback else 'v2'
   marker=cache.metrics['memory_proof_route.'+route]
   self.assertEqual(marker,{'calls':1,'inclusive_wall_seconds':0.,'inclusive_cpu_seconds':0.})
   self.assertTrue(value.startswith('cm4-memory-legacy-v1:' if fallback else 'cm4-memory-merkle-v2:'))
   self.assertEqual(cache.metrics['memory_seal.before']['calls'],1)
 def test_existing_binding_fingerprint_unchanged(self):
  value={1:'query case','1':'candidate case',('need','scope'):{'span'}}
  self.assertEqual(sc.fingerprint(value),sc.fingerprint_reference(value))

if __name__=='__main__':unittest.main()
