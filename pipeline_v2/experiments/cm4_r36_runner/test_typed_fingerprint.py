import random,unittest
from .session_cache import fingerprint_reference
from .typed_fingerprint import fingerprint,equivalent
class Text(str):pass
class Mapping(dict):pass
class Members(set):pass
class Box:
 def __init__(self,items):self.items=items
class TypedFingerprintTests(unittest.TestCase):
 def test_seeded_exact_500(self):
  rng=random.Random(139371)
  leaves=[None,True,False,0,-23,1.25,-0.0,'','str','định danh','x\\\"\n\t']
  def generate(depth):
   if depth<=0 or rng.random()<.4:return rng.choice(leaves)
   kind=rng.randrange(5)
   if kind==0:return [generate(depth-1) for _ in range(rng.randrange(5))]
   if kind==1:return tuple(generate(depth-1) for _ in range(rng.randrange(5)))
   if kind==2:return {rng.choice([0,1,'1','x',('tuple',2)]):generate(depth-1) for _ in range(rng.randrange(5))}
   if kind==3:return set(rng.sample([0,1,2,'a','đ',('x',3)],rng.randrange(6)))
   return Box(generate(depth-1))
  for index in range(500):
   value=generate(5)
   with self.subTest(index=index):self.assertEqual(fingerprint(value),fingerprint_reference(value))
 def test_subclass_shared_mutation_and_large_literals(self):
  text=Text('same');text.identity='one';shared={'payload':['long'*20000]};value={text:shared,'same':shared,'again':shared}
  self.assertEqual(fingerprint(value),fingerprint_reference(value));before=fingerprint(value)
  text.identity='two';shared['payload'].append('new');self.assertNotEqual(before,fingerprint(value));self.assertEqual(fingerprint(value),fingerprint_reference(value))
  values=['value'+str(i)+'-'*10000 for i in range(900)];self.assertEqual(fingerprint(values),fingerprint_reference(values))
 def test_equivalence_verdicts_500_and_field_mutations(self):
  import copy,types
  rng=random.Random(199007)
  for index in range(500):
   left={'state':{'pending_action':rng.choice([None,{'ref':'r'+str(index)}]),'tokens':rng.randrange(100),'rows':[(index,'x'),[True,False,None]],'seen':{'a','b'}},'unusual':{('need',index):Box([index,-0.0,float('nan')])}}
   right=copy.deepcopy(left)
   if index%3==0:right['state']['tokens']+=1
   if index%7==0:right['unusual'][('need',index)].items[0]=-1
   with self.subTest(index=index):self.assertEqual(equivalent(left,right),fingerprint_reference(left)==fingerprint_reference(right))
  state=types.SimpleNamespace(current_records={'a':1},in_flight={'payload':'source'},pending_action={'target':'r'},last_receipt={'tokens':2},rights={'cite':True},coverage=[(1,5)])
  for field in vars(state):
   left={'state':vars(state)};right=copy.deepcopy(left);right['state'][field]={'mutation':True}
   self.assertFalse(equivalent(left,right));self.assertEqual(equivalent(left,right),fingerprint_reference(left)==fingerprint_reference(right))
  for left,right in ((Mapping(x=1),Mapping(x=2)),(Members({1}),Members({2})),(False,0),(1,1.0),(-0.0,0.0),(float('nan'),float('nan')),(Text('x'),Text('x')),({'x':[]},{'x':()})):
   self.assertEqual(equivalent(left,right),fingerprint_reference(left)==fingerprint_reference(right))
 def test_unsupported_same_failure(self):
  for fn in (fingerprint,fingerprint_reference):
   with self.assertRaises(ValueError):fn(b'bytes are not a protocol value')
if __name__=='__main__':unittest.main()
