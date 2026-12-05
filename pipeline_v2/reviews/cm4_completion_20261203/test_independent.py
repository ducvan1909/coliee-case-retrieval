"""Independent completion gates: no provider/network, real runtime state boundaries."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import importlib.util,json,socket,sys,unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
import types
fixture_path=ROOT/'pipeline_v2/reviews/cm4_consolidation_20261203/verification/test_independent.py'
helpers=types.ModuleType('fixture_helpers');helpers.__file__=str(fixture_path)
# Reuse recorded-source fixture methods through the canonical compute imports; no production code is patched.
fixture_text=fixture_path.read_text(encoding='utf-8').replace('pipeline_v2.experiments.cm4_gpu_schedule','pipeline_v2.experiments.cm4_modal_runtime.compute')
exec(compile(fixture_text,str(fixture_path),'exec'),helpers.__dict__)
from pipeline_v2.experiments.cm4_modal_runtime import retrieval_policy as policy
from pipeline_v2.agent_harness.contracts import HarnessError
class CompletionTests(unittest.TestCase):
 def setUp(self):
  for name in ['connect','connect_ex']:
   p=patch.object(socket.socket,name,side_effect=AssertionError('Network forbidden'));p.start();self.addCleanup(p.stop)
 def fixture(self):
  h=helpers.IndependentWaveTests(methodName='test_embeddingcap_blocks_entire_burst');h.setUpClass();return h
 def test_durable_origin_missing_requestedargs_only_when_original_action_successful(self):
  all_events,ctx,key=helpers.recorded();starts={e['action_id']:e for e in all_events if e['kind']=='action_started'}
  events=None
  for event in all_events:
   if event['kind']=='action_result' and event.get('status')=='success' and event.get('action_id') in starts:
    candidate=[starts[event['action_id']],event]
    try:policy.verify_accepted_reasons(ctx,candidate)
    except HarnessError:continue
    events=candidate;break
  self.assertIsNotNone(events,'Real recorded origin must be located, not fabricated')
  ctx['source_gate'][key].pop('requested_args')
  before=deepcopy(ctx);normalized=policy.verify_accepted_reasons(ctx,events);self.assertEqual(ctx,before)
  self.assertEqual(normalized['source_gate'][key]['requested_args']['reason'],ctx['source_gate'][key]['reason'])
  from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze
  p=freeze(normalized,'065831.txt',helpers.raw('065831.txt'),{'embedding':{},'reranker':{}},retrieval_policy=policy.REASON_SOURCE_POLICY)
  self.assertEqual(p['items'][0]['action']['args']['_m6_need']['reason_query'],ctx['source_gate'][key]['reason'])
  for mode in ['no_events','failed_origin','unrelated_action','changed_reason','stale_revision','wrong_proposition','present_wrong_args']:
   es=deepcopy(events);c=deepcopy(ctx)
   if mode=='no_events':es=[]
   elif mode=='failed_origin':
    for e in es:
     if e['kind']=='action_result':e['status']='failure'
   elif mode=='unrelated_action':
    for e in es:
     if e['kind']=='action_started':e['action']['action']='show_context_page'
   elif mode=='changed_reason':c['source_gate'][key]['reason']='forged without requested args'
   elif mode=='stale_revision':c['source_gate'][key]['decision_revision']+=1
   elif mode=='wrong_proposition':c['source_gate'][key]['proposition']['text']+=' changed'
   else:c['source_gate'][key]['requested_args']={'reason':'present but wrong'}
   with self.subTest(mode=mode),self.assertRaises(HarnessError):policy.verify_accepted_reasons(c,es)
 def test_missingargs_normalization_flows_through_registry_and_cached_native_action(self):
  from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze
  from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CacheRegistry
  events,ctx,key=helpers.recorded();ctx['source_gate'][key].pop('requested_args');before=deepcopy(ctx)
  normalized=policy.verify_accepted_reasons(ctx,events)
  plan=freeze(normalized,'065831.txt',helpers.raw('065831.txt'),{'embedding':{},'reranker':{}},retrieval_policy=policy.REASON_SOURCE_POLICY)
  h=self.fixture()
  with TemporaryDirectory(dir=OUT) as d:
   run,e,r,se,j,records=h.run_wave(d,plan,h.limits());run.run()
   reg=CacheRegistry(run.plan['bindings'],validate_context=lambda c:policy.verify_accepted_reasons(c,events));reg.add(run.cache)
   self.assertIn(key,reg.ready(ctx));action=deepcopy(plan['items'][0]['action'])
   for name in ['retrieval_policy','retrieval_branches','reason_query','reason_provenance']:action['args']['_m6_need'].pop(name)
   result=reg.lookup(action,ctx,helpers.raw,run.plan['bindings']);self.assertEqual(set(result.candidates),{'009880.txt','036378.txt'})
   self.assertEqual(ctx,before)
 def test_old_fresh_factories_cannot_create_new_namespace(self):
  from pipeline_v2.experiments.cm4_modal_runtime import native,historical_fresh_case
  from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
  with TemporaryDirectory(dir=OUT) as d:
   b=Path(d);mp=b/'m.json';write_once(mp,{'retired_factory_probe':True})
   with self.assertRaises((ValueError,RuntimeError)):native.prepare_native_spec(ROOT,mp,b/'w',b/'spec.json')
   with self.assertRaises((ValueError,RuntimeError)):historical_fresh_case.make_spec(ROOT,mp,b/'old')
   self.assertFalse((b/'spec.json').exists())
   for version in ['cm4-cloud-native-v1','cm4-independent-fresh-case-v1']:
    with self.subTest(version=version),self.assertRaises(ValueError):native.validate_native_spec({'version':version},{},ROOT,b/'newnamespace')
 def test_checkpoint_fault_resume_matrix(self):
  matrix=[]
  for stage in ['helper_spawned','helper_raw','helper_receipt','helper_cache','helper_wave_complete']:
   with self.subTest(stage=stage),TemporaryDirectory(dir=OUT) as d:
    h=self.fixture();fired=[]
    def checkpoint(reason):
     if reason==stage and not fired:fired.append(reason);raise RuntimeError('independentfault '+stage)
    run,e,r,se,j,records=h.run_wave(d,h.plan(),h.limits(),checkpoint=checkpoint)
    with self.assertRaises(BaseException):run.run()
    self.assertEqual(fired,[stage]);paidbefore=deepcopy(j.usage())
    resumed,e2,r2,se2,j2,_=h.run_wave(d,h.plan(),h.limits(),records);resumed.embedding=e;resumed.reranker=r
    out=resumed.run();self.assertEqual(out['status'],'success');self.assertEqual(len(e.calls),2);self.assertEqual(len(r.calls),1)
    self.assertEqual(j2.usage()['embedding']['physical_requests'],2);self.assertEqual(j2.usage()['reranker']['physical_requests'],1)
    matrix.append({'checkpoint':stage,'embedding_calls':len(e.calls),'rank_calls':len(r.calls),'pre_resume_usage':paidbefore,'final_usage':j2.usage()})
  (OUT/'fault-matrix.json').write_text(json.dumps(matrix,indent=2)+'\n',encoding='utf-8')
 def test_rank_specific_checkpoint_recovery_without_duplicate(self):
  for stage in ['helper_spawned','helper_raw','helper_receipt']:
   with self.subTest(stage=stage),TemporaryDirectory(dir=OUT) as d:
    h=self.fixture();fired=[];holder={}
    def checkpoint(reason):
     ads=holder['journal'].admissions()
     if reason==stage and any(x['component']=='reranker' for x in ads) and not fired:
      fired.append(reason);raise RuntimeError('rankonlyfault')
    run,e,r,se,j,records=h.run_wave(d,h.plan(),h.limits(),checkpoint=checkpoint);holder['journal']=j
    with self.assertRaises(BaseException):run.run()
    self.assertEqual(fired,[stage]);self.assertEqual(len(r.calls),1)
    resumed,*_=h.run_wave(d,h.plan(),h.limits(),records);resumed.embedding=e;resumed.reranker=r
    out=resumed.run();self.assertEqual(out['status'],'success');self.assertEqual((len(e.calls),len(r.calls)),(2,1))
 def test_fusion_prepared_stage_boundary_resume_reuses_paid_embeddings(self):
  from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
  for afterbinding in [False,True]:
   with self.subTest(afterbinding=afterbinding),TemporaryDirectory(dir=OUT) as d:
    h=self.fixture();run,e,r,se,j,records=h.run_wave(d,h.plan(),h.limits());original=storage.write;fired=[]
    def fault(path,value):
     path=Path(path)
     if not fired and path.name==('prepared.binding.json' if afterbinding else 'prepared.json'):
      fired.append(str(path))
      if afterbinding:original(path,value)
      raise RuntimeError('fusionstageboundary')
     return original(path,value)
    with patch.object(storage,'write',side_effect=fault),self.assertRaises(RuntimeError):run.run()
    self.assertEqual(len(e.calls),2);self.assertEqual(r.calls,[])
    resumed,*_=h.run_wave(d,h.plan(),h.limits(),records);resumed.embedding=e;resumed.reranker=r
    result=resumed.run();self.assertEqual(result['status'],'success');self.assertEqual((len(e.calls),len(r.calls)),(2,1))
 def test_checkpoint_registry_tracks_branch_stages_and_identity_seals(self):
  from pipeline_v2.checkpoint_tracking import Registry,activate
  h=self.fixture()
  with TemporaryDirectory(dir=OUT) as d:
   run,e,r,se,j,records=h.run_wave(d,h.plan(),h.limits());registry=Registry({'work':Path(d)})
   with activate(registry):run.run()
   with registry.barrier() as changes:paths={x['path'] for x in changes['files']}
   stages=[p for p in Path(d).rglob('*.json') if p.name in ['vector.json','lexical.json','hybrid.json','prepared.json'] or p.name.endswith('.binding.json')]
   self.assertGreaterEqual(len(stages),14)
   self.assertTrue(all('work/'+p.relative_to(d).as_posix() in paths for p in stages))
   self.assertTrue(all('work/'+p.relative_to(d).as_posix()+'.sha256' in paths for p in stages))
 def test_archived_variants_cover_original_gw3_pins(self):
  from pipeline_v2.compatibility.cm4_sources import source_bytes
  plan=json.loads((ROOT/'cache/gw3/plan.json').read_bytes());checked=[]
  for absolute,expected in plan['bindings']['code'].items():
   name='/'.join(x for x in absolute.replace(chr(92),'/').split('/') if x);name=name[name.index('pipeline_v2/'):]
   if '/cm4_gpu_schedule/' not in name:continue
   content=source_bytes(name,expected);self.assertEqual(sha256(content).hexdigest(),expected);checked.append(name)
  self.assertEqual(len(checked),9)
  with self.assertRaises(ValueError):source_bytes(checked[0],'0'*64)
 def test_archive_fallback_only_explicit_pinned_compatibility(self):
  from pipeline_v2.experiments.cm4_modal_runtime.bundle import verified_source_digest
  from pipeline_v2.compatibility.cm4_sources import source_bytes,restore_explicit
  name='pipeline_v2/experiments/cm4_gpu_schedule/core.py';plan=json.loads((ROOT/'cache/gw3/plan.json').read_bytes());expected=next(v for k,v in plan['bindings']['code'].items() if k.replace(chr(92),'/').replace('//','/').endswith(name))
  with TemporaryDirectory(dir=OUT) as d:
   base=Path(d);m={'layer':{'historical_compatibility_files':[name]}}
   self.assertEqual(verified_source_digest(base,name,expected,m),expected)
   with self.assertRaises((ValueError,FileNotFoundError)):verified_source_digest(base,name,expected,{})
   with self.assertRaises(ValueError):verified_source_digest(base,name,'0'*64,m)
   target=base/'explicitrestore';proof=restore_explicit(target);self.assertFalse(proof['execution_authorized']);self.assertGreaterEqual(proof['files'],23)
   self.assertEqual((target/name).read_bytes(),source_bytes(name))
   with self.assertRaises(ValueError):restore_explicit(target)
 def test_active_source_closure_has_no_retired_packages_or_test_modules(self):
  from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
  paths=source_closure(ROOT)
  for required in ['pipeline_v2/experiments/cm4_modal_runtime/compute/core.py','pipeline_v2/experiments/cm4_modal_runtime/compute/cache.py','pipeline_v2/experiments/cm4_modal_runtime/compute/storage.py','pipeline_v2/experiments/cm4_modal_runtime/raw_capture.py','pipeline_v2/compatibility/cm4_sources.py']:
   self.assertIn(required,paths)
  self.assertFalse([p for p in paths if '/cm4_gpu_schedule/' in p or '/cm4_citation_p3/' in p or '/tests/' in p or '/reviews/' in p])
  (OUT/'source-closure.json').write_text(json.dumps({'files':sorted(paths),'source_hashes':{p:sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}},indent=2)+'\n',encoding='utf-8')
 def test_isolated_entrypoint_imports_are_inside_declared_closure(self):
  import subprocess
  code="""import sys,socket,importlib,json
from pathlib import Path
root=Path(sys.argv[1]);sys.path.insert(0,str(root));sys.dont_write_bytecode=True
def blocked(*a,**k):raise AssertionError('No network in import closure gate')
socket.socket.connect=blocked;socket.socket.connect_ex=blocked
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure,ENTRY_ROOTS
closure=source_closure(root)
for name in ENTRY_ROOTS:importlib.import_module(name)
loaded=set()
for name,module in tuple(sys.modules.items()):
 f=getattr(module,'__file__',None)
 if name.startswith('pipeline_v2') and f and Path(f).resolve().is_relative_to(root):loaded.add(Path(f).resolve().relative_to(root).as_posix())
missing=loaded-closure
print(json.dumps({'loaded':sorted(loaded),'closure_count':len(closure),'missing':sorted(missing)}))
raise SystemExit(1 if missing else 0)
"""
  result=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-I','-B','-c',code,str(ROOT)],capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stderr+'\n'+result.stdout)
  proof=json.loads(result.stdout.strip().splitlines()[-1]);self.assertEqual(proof['missing'],[])
  (OUT/'import-closure.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
 def test_old_sealed_collect_inspect_survives_current_runtime_retirement(self):
  from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
  package=ROOT/'cache/cm4-prepared/6b201c6f64961cd029c90e49-c4a1c56e0ce8';before=sha256((package/'complete.json').read_bytes()).hexdigest();old=json.loads((package/'plan.json').read_bytes())
  plan=inspect_package(package,root=ROOT,require_worktree=False);self.assertEqual(plan,old);self.assertEqual(plan['provider_request_caps']['embedding'],23)
  self.assertEqual(sha256((package/'complete.json').read_bytes()).hexdigest(),before)
  with self.assertRaises(ValueError):inspect_package(package,root=ROOT,require_worktree=True)
if __name__=='__main__':unittest.main(verbosity=2)
