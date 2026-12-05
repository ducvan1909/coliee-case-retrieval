"""Independent allowance validation; no network or model execution."""
from copy import deepcopy
from hashlib import sha256
import json,socket,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile as profile,fresh_case as fresh
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CheckpointJournal
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case_worker import current_manifest
OUT=Path(__file__).resolve().parent
EXPECTED={'embedding':{'max_requests':46,'max_input_tokens':522720},'reranker':{'max_requests':24,'max_reserved_tokens':149684224}}
def manifest():
 m=current_manifest()
 for name in ['runtime_profile','retrieval_policy','historical_fresh_case']:
  rel='pipeline_v2/experiments/cm4_modal_runtime/'+name+'.py';m['code'][rel]=digest(ROOT/rel);m['files'][rel]={'sha256':m['code'][rel],'bytes':(ROOT/rel).stat().st_size}
 return m
class AllowanceTests(unittest.TestCase):
 def setUp(self):
  for n in ['connect','connect_ex']:
   p=patch.object(socket.socket,n,side_effect=AssertionError('No network/provider'));p.start();self.addCleanup(p.stop)
 def test_exactfreshallowance_baseunchanged_and_tamper_rejected(self):
  with TemporaryDirectory(dir=OUT) as d:
   b=Path(d);m=manifest();before=deepcopy(m);mp=b/'m.json';write_once(mp,m);oldhash=digest(mp);s=fresh.make_spec(ROOT,mp,b/'work')
   self.assertEqual(m,before);self.assertEqual(digest(mp),oldhash);self.assertEqual(m['remaining_budgets']['embedding']['max_requests'],23)
   for component,fields in EXPECTED.items():
    for field,value in fields.items():self.assertEqual(s[component+'_budget'][field],value)
   self.assertEqual(s['controller_budget'],m['remaining_budgets']['controller']);self.assertEqual(s['campaign']['remaining_child_allowance'],{'controller':1109,'embedding':46,'reranker':24})
   fresh.validate_spec(s,m,ROOT,b/'work')
   for component,fields in EXPECTED.items():
    for field,value in fields.items():
     for changed in [value+1,value-1]:
      x=deepcopy(s);x[component+'_budget'][field]=changed
      with self.subTest(component=component,field=field,value=changed),self.assertRaises(ValueError):fresh.validate_spec(x,m,ROOT,b/'work')
   x=deepcopy(s);x['runtime_profile']['helper_allowance']['embedding']['max_requests']=47
   with self.assertRaises(ValueError):fresh.validate_spec(x,m,ROOT,b/'work')
 def test_float_budget_and_profile_numeric_aliases_rejected(self):
  with TemporaryDirectory(dir=OUT) as d:
   b=Path(d);m=manifest();mp=b/'m.json';write_once(mp,m);s=fresh.make_spec(ROOT,mp,b/'work')
   for component,fields in EXPECTED.items():
    for field,value in fields.items():
     x=deepcopy(s);x[component+'_budget'][field]=float(value)
     with self.subTest(kind='budget',component=component,field=field),self.assertRaises(ValueError):fresh.validate_spec(x,m,ROOT,b/'work')
     x=deepcopy(s);x['runtime_profile']['helper_allowance'][component][field]=float(value)
     with self.subTest(kind='profile',component=component,field=field),self.assertRaises(ValueError):fresh.validate_spec(x,m,ROOT,b/'work')
 def test_realworker_manager_journal_effective_allowance(self):
  from pipeline_v2.experiments.cm4_modal_runtime import worker
  from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
  from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
  actual=[];original=CloudCacheManager.install
  def inspect(manager,*args,**kw):actual.append(deepcopy(manager.journal.limits));return original(manager,*args,**kw)
  with TemporaryDirectory(dir=OUT) as d:
   b=Path(d);work=b/'work';work.mkdir();m=manifest();mp=b/'m.json';write_once(mp,m);s=fresh.make_spec(ROOT,mp,work)
   with patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),patch.object(CloudCacheManager,'install',inspect):
    result=worker.execute(s,ROOT,work,lambda _:None,mode='prepare',manifest=m,max_new_controller_calls=1109,allow_materialization=False)
   self.assertEqual(result['provider_calls'],0);self.assertEqual(result['status'],'PASS_CLOUD_FRESH_CASE_PREFLIGHT');self.assertEqual(len(actual),1)
   for component,fields in EXPECTED.items():
    for field,value in fields.items():self.assertEqual(actual[0][component][field],value)
   self.assertEqual(actual[0]['embedding']['max_logical_items'],46);self.assertEqual(actual[0]['reranker']['max_logical_items'],24)
 def test_embedding46_admissions_and47wholeburst_rejection(self):
  def burst(count):return [(fingerprint(['emb',i]),{'texts':['offline'+str(i)]},{'input_tokens':1,'logical_items':1}) for i in range(count)]
  with TemporaryDirectory(dir=OUT) as d:
   j=CheckpointJournal(d,EXPECTED,lambda _:None);j.preflight('embedding',burst(46));calls=[]
   for key,payload,res in burst(46):j.submit(key,'embedding',payload,res,lambda p:calls.append(p) or SimpleNamespace(object_id='fc-offline-'+str(len(calls))))
   self.assertEqual(len(calls),46);self.assertEqual(j.usage()['embedding']['physical_requests'],46)
   with self.assertRaises(HarnessError):j.preflight('embedding',burst(47))
   self.assertEqual(len(calls),46);self.assertEqual(len(j.admissions()),46)
  with TemporaryDirectory(dir=OUT) as d:
   j=CheckpointJournal(d,EXPECTED,lambda _:None)
   with self.assertRaises(HarnessError):j.preflight('embedding',burst(47))
   self.assertEqual(j.admissions(),[])
  for tokens,ok in [(522720,True),(522721,False)]:
   with TemporaryDirectory(dir=OUT) as d:
    j=CheckpointJournal(d,EXPECTED,lambda _:None);req=(fingerprint(['embtokens',tokens]),{'texts':['offline']},{'input_tokens':tokens,'logical_items':1})
    if ok:j.preflight('embedding',[req])
    else:
     with self.assertRaises(HarnessError):j.preflight('embedding',[req])
    self.assertEqual(j.admissions(),[])
 def test_rerank_token_newcap_boundary_and_oldcap_exceeded(self):
  newcap=149684224;oldcap=74842112
  for value,ok in [(oldcap+1,True),(newcap,True),(newcap+1,False)]:
   with TemporaryDirectory(dir=OUT) as d:
    j=CheckpointJournal(d,EXPECTED,lambda _:None);key=fingerprint(['rank',value]);item=(key,{'query':'offline','documents':['fixture']},{'reserved_tokens':value,'logical_items':1});calls=[]
    if ok:
     j.preflight('reranker',[item]);j.submit(key,'reranker',item[1],item[2],lambda p:calls.append(p) or SimpleNamespace(object_id='fc-rank'))
     self.assertEqual(len(calls),1)
    else:
     with self.assertRaises(HarnessError):j.preflight('reranker',[item])
     self.assertEqual(j.admissions(),[])
 def test_same_fresh_run_grant_and_new_request_file(self):
  from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as svc
  from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare as hp
  self.assertEqual(svc.RUN,'cpu-fresh-053591-consolidated-20261203-01');self.assertEqual(svc.GRANT_KEY,'independent-case:'+fresh.QUERY+':'+fresh.QUERY_SHA+':consolidated-v1')
  with TemporaryDirectory(dir=OUT) as d:
   path=hp.consolidated_request(Path(d));self.assertEqual(path.name,'cm4-consolidated-fresh-request-v2.json');v=read_json(path)
   self.assertEqual(v['launch_template']['runtime_profile']['helper_allowance']['embedding']['max_requests'],46)
 def test_handoffplan_uses_effective46_not_base23(self):
  from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare as hp
  from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as svc
  with TemporaryDirectory(dir=OUT) as d:
   b=Path(d);(b/'bundle').mkdir();m=manifest()
   for n in ['manifest.json','base-manifest.json','archive-reference.json']:write_once(b/'bundle'/n,m if n=='manifest.json' else {})
   (b/'bundle/overlay.tar').write_bytes(b'offlinepackagefixture');launch=svc.launch(digest(b/'bundle/manifest.json'));write_once(b/'launch.json',launch)
   req=hp._default_request();req.update(stage='fresh-case',run_id=svc.RUN,launch_template_sha256=hp._hash(launch))
   meta={'execution_target':{},'source_fingerprint':'f'*64}
   p=hp._plan(b,req,meta,m,launch)
   self.assertEqual(p['provider_request_caps'],{'controller':1109,'embedding':46,'reranker':24});self.assertEqual(p['effective_helper_allowance'],profile.ALLOWANCE)
   self.assertEqual(m['remaining_budgets']['embedding']['max_requests'],23)
   # Collect derives the sealed v2 package from its own allowance, even if future defaults differ.
   future=deepcopy(m['remaining_budgets']);future['embedding']['max_requests']=777
   with patch.object(profile,'effective_budgets',return_value=future):
    retained=hp._plan(b,req,meta,m,launch)
   self.assertEqual(retained,p)
 def test_old_claim_same_oncefence_blocks_new_profile(self):
  from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as svc
  from pipeline_v2.experiments.cm4_modal_runtime.tests.test_resume_service import MemoryOwners
  config=svc.launch('a'*64);oldgrant={'version':svc.VERSION,'runtime_profile':{'version':'cm4-consolidated-runtime-v1'},'embedding_requests':23}
  owners=MemoryOwners({svc.GRANT_KEY:deepcopy(oldgrant)})
  before=deepcopy(owners.entries)
  with self.assertRaises(RuntimeError):svc.claim(owners,config,'a'*24)
  self.assertEqual(owners.entries,before)
 def test_actual_old_prepared_collect_inspection_unchanged(self):
  from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
  package=ROOT/'cache/cm4-prepared/6b201c6f64961cd029c90e49-c4a1c56e0ce8'
  before={str(p):digest(p) for p in package.rglob('*') if p.is_file() and 'execution' not in p.relative_to(package).parts}
  old=read_json(package/'plan.json');result=inspect_package(package,root=ROOT,require_worktree=False)
  self.assertEqual(result,old);self.assertEqual(result['provider_request_caps']['embedding'],23)
  self.assertNotIn('helper_allowance',result['runtime_profile'])
  self.assertEqual(before,{str(p):digest(p) for p in package.rglob('*') if p.is_file() and 'execution' not in p.relative_to(package).parts})
  with self.assertRaises(ValueError):inspect_package(package,root=ROOT,require_worktree=True)

if __name__=='__main__':unittest.main(verbosity=2)
