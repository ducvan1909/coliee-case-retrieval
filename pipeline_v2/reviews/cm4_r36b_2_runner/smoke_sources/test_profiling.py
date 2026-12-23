import unittest,types
from pipeline_v2.experiments.cm4_r36_runner.profiling import Profiler
class ProfileTests(unittest.TestCase):
 def test_nested_and_exception(self):
  p=Profiler()
  with p.measure('outer'):
   with p.measure('inner'):sum(range(300))
  with self.assertRaises(ValueError):
   with p.measure('error'):raise ValueError('fixture')
  self.assertEqual(p.rows['inner']['calls'],1);self.assertEqual(p.rows['error']['calls'],1)
  self.assertGreaterEqual(p.rows['outer']['inclusive_wall_seconds'],p.rows['inner']['inclusive_wall_seconds']);self.assertFalse(p.stack)
 def test_restore_and_static(self):
  class C:
   @staticmethod
   def f(x):return x+1
  original=C.__dict__['f'];p=Profiler();p.wrap(C,'f','f');self.assertEqual(C.f(2),3);p.close();self.assertIs(C.__dict__['f'],original)
 def test_contextmanager(self):
  import contextlib
  @contextlib.contextmanager
  def cm():yield 4
  mod=types.SimpleNamespace(cm=cm);p=Profiler();p.wrap(mod,'cm','cm',True)
  with mod.cm() as value:self.assertEqual(value,4)
  self.assertEqual(p.rows['cm.enter']['calls'],1);self.assertEqual(p.rows['cm.exit']['calls'],1);p.close();self.assertIs(mod.cm,cm)
if __name__=='__main__':unittest.main()
