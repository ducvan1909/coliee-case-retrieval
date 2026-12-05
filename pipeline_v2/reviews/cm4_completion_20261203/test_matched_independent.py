"""Independent T1 paired retrieval protocol tests, no actual providers."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import json,sys,socket,unittest,types
from tempfile import TemporaryDirectory
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
f=ROOT/'pipeline_v2/reviews/cm4_consolidation_20261203/verification/test_independent.py';h=types.ModuleType('helpers');h.__file__=str(f);exec(compile(f.read_text(encoding='utf-8').replace('pipeline_v2.experiments.cm4_gpu_schedule','pipeline_v2.experiments.cm4_modal_runtime.compute'),str(f),'exec'),h.__dict__)
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import matched_retrieval as matched
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CheckpointJournal
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.m6_hybrid import fuse_m6_channels
class MatchedTests(unittest.TestCase):
 def setUp(self):
  for n in ['connect','connect_ex']:
   p=patch.object(socket.socket,n,side_effect=AssertionError('Network forbidden'));p.start();self.addCleanup(p.stop)
 def fixture(self):
  helper=h.IndependentWaveTests(methodName='test_embeddingcap_blocks_entire_burst');helper.setUpClass();plan=helper.plan();plan['bindings']['reranker']['function_id']='offline';plan['source_hash']=sha256(h.raw('065831.txt')).hexdigest();return helper,plan
 def hybrids(self,item):
  session=h.FakeSession(item['branches']['reason']['query']);out={}
  for branch in item['branches'].values():
   text=branch['query'];v=session.search_with_attested_query_vector(text,'065831.txt',{'texts':[text]},20,{'query':text});v['hits']=fuse_m6_channels(v['channels'],50);out[text]=v
  return out
 def test_pair_same_source_query_pool50_top10_independent_candidates(self):
  helper,plan=self.fixture();item=plan['items'][0];prepared=matched.prepare_pair(item,self.hybrids(item),h.raw,lambda *_:[])
  self.assertEqual(prepared['query'],item['query']);self.assertEqual(set(prepared['arms']),{'source_only','dual'});self.assertEqual(len(prepared['documents']),2)
  for arm in prepared['arms'].values():self.assertEqual((arm['query'],arm['pool_limit'],arm['review_limit']),(item['query'],50,10))
  result=matched.finish_pair(prepared,[.9,.8]);self.assertEqual({x['case_id'] for x in result['source_only']['hits']},{'036378.txt'});self.assertEqual({x['case_id'] for x in result['dual']['hits']},{'036378.txt','009880.txt'})
  source_refs={p['hit_ref']:p['score'] for p in result['source_only']['dual_retrieval']['scored_passages']};dual_refs={p['hit_ref']:p['score'] for p in result['dual']['dual_retrieval']['scored_passages']};self.assertTrue(all(dual_refs[k]==v for k,v in source_refs.items()))
  with self.assertRaises(HarnessError):matched.finish_pair(prepared,[.1])
 def execute(self,d,plan,limits,checkpoint=None):
  records={};emb=h.FakeProvider('embedding',records);rank=h.FakeProvider('reranker',records);session=h.FakeSession(plan['items'][0]['branches']['reason']['query']);checkpoint=checkpoint or (lambda _:None);journal=CheckpointJournal(Path(d)/'rpc',limits,checkpoint)
  def wait(cid,receipt):
   kind,payload=records[cid];return {'texts':payload['texts'],'vectors':[[1]],'input_tokens':3,'remote_elapsed_seconds':.1} if kind=='embedding' else {'scores':[.9]*len(payload['documents']),'input_tokens':7,'output_tokens':0,'inference_seconds':.1}
  def run():return matched.execute_plan(plan,d,session,h.raw,lambda *_:[],emb,rank,journal,checkpoint,wait=wait)
  return run,emb,rank,journal,session
 def test_execute_shared_embedding_single_rank_and_terminal_reuse(self):
  helper,plan=self.fixture()
  with TemporaryDirectory(dir=OUT) as d:
   run,e,r,j,se=self.execute(d,plan,helper.limits());out=run();self.assertEqual(out['status'],'complete');self.assertEqual((len(e.calls),len(r.calls)),(2,1));self.assertEqual(out['controller_requests'],0);self.assertFalse(out['gold_loaded'])
   self.assertEqual(r.calls[0]['query'],plan['items'][0]['query']);self.assertFalse(any('gold' in k for k in r.calls[0]));usage=deepcopy(j.usage());again=run();self.assertEqual(again,out);self.assertEqual(j.usage(),usage);self.assertEqual((len(e.calls),len(r.calls)),(2,1))
 def test_cap_before_any_provider_and_existing_unknown_blocks(self):
  helper,plan=self.fixture()
  for which in ['embedding','reranker']:
   with self.subTest(cap=which),TemporaryDirectory(dir=OUT) as d:
    limits=helper.limits();limits[which]['max_requests']=0;run,e,r,j,se=self.execute(d,plan,limits)
    with self.assertRaises(HarnessError):run()
    self.assertEqual((e.calls,r.calls,j.admissions()),([],[],[]))
  with TemporaryDirectory(dir=OUT) as d:
   run,e,r,j,se=self.execute(d,plan,helper.limits());key='a'*64
   def crash(_):raise RuntimeError('unknownspawn')
   with self.assertRaises(RuntimeError):j.submit(key,'embedding',{'texts':['old unknown']},{'input_tokens':1,'logical_items':1},crash)
   with self.assertRaises(HarnessError):run()
   self.assertEqual((e.calls,r.calls),([],[]));self.assertEqual(len(j.admissions()),1)
 def test_matched_checkpoint_faults_recover_one_shared_rank_without_doublecharge(self):
  for target in ['matched_hybrids','matched_prepared','matched_results','matched_complete','helper_raw']:
   with self.subTest(target=target),TemporaryDirectory(dir=OUT) as d:
    helper,plan=self.fixture();fired=[]
    def checkpoint(stage):
     if stage==target and not fired:fired.append(stage);raise RuntimeError('matchedfault')
    run,e,r,j,se=self.execute(d,plan,helper.limits(),checkpoint)
    with self.assertRaises(BaseException):run()
    self.assertEqual(fired,[target])
    # Keep same transport objects/call IDs and use a new durable journal instance.
    journal=CheckpointJournal(Path(d)/'rpc',helper.limits(),lambda _:None)
    def wait(cid,receipt):
     component,payload=(e.records if cid in e.records else r.records)[cid]
     return {'texts':payload['texts'],'vectors':[[1]],'input_tokens':3,'remote_elapsed_seconds':.1} if component=='embedding' else {'scores':[.9]*len(payload['documents']),'input_tokens':7,'output_tokens':0,'inference_seconds':.1}
    out=matched.execute_plan(plan,d,se,h.raw,lambda *_:[],e,r,journal,lambda _:None,wait=wait)
    self.assertEqual(out['status'],'complete');self.assertEqual((len(e.calls),len(r.calls)),(2,1));self.assertEqual(out['usage']['embedding']['physical_requests'],2)
 def test_frozen_survey_first_real_closure_prefix_only(self):
  events,ctx,key=h.recorded();first=next(e for e in events if(e.get('cm_context') or{}).get('survey',{}).get('phase')=='retrieval')
  frozen=matched.frozen_survey(events,h.raw('065831.txt'),query_case='065831.txt');self.assertEqual(frozen['closure_seq'],first['seq']);self.assertEqual(frozen['original_context_sha256'],fingerprint(first['cm_context']))
  self.assertEqual(frozen['source_sha256'],sha256(h.raw('065831.txt')).hexdigest());self.assertNotIn('gold',frozen)
 def test_offline_stagecoverage_and_final_metrics_preserve_distinct_evidence_levels(self):
  from pipeline_v2.experiments.cm4_modal_runtime.evaluation import evaluate_matched,evaluate_fresh
  helper,plan=self.fixture()
  with TemporaryDirectory(dir=OUT) as d:
   run,e,r,j,se=self.execute(d,plan,helper.limits());result=run();out=evaluate_matched(result,{'009880.txt','036378.txt'})
  self.assertEqual(out['aggregate']['source_only']['shortlist']['gold_count'],1);self.assertEqual(out['aggregate']['dual']['shortlist']['gold_count'],2);self.assertIsNone(out['final_selected_count']);self.assertEqual(out['physical_usage_shared_once'],result['usage'])
  review=json.loads((ROOT/'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/terminal-review.json').read_bytes())
  worker=json.loads((ROOT/'cache/f053591/result.json').read_bytes())['result']['result'];gold={'009880.txt','030760.txt','036378.txt','038147.txt'}
  m=evaluate_fresh(worker,review,gold);self.assertEqual((m['tp'],m['fp'],m['fn']),(1,2,3));self.assertEqual(m['pending_pairs'],0);self.assertEqual(m['finalized_pairs'],145);self.assertEqual(m['run_status'],'partial')
 def test_campaign_dryrun_no_rpc_savedcall_collectonly_unknown_stops(self):
  from pipeline_v2.experiments.cm4_modal_runtime import campaign
  with TemporaryDirectory(dir=OUT) as d:
   root=Path(d);packages=[]
   for n,stage in enumerate(['retrieval-compare','fresh-case']):
    package=root/'cache/cm4-prepared'/str(n);package.mkdir(parents=True);plan={'stage':stage,'bundle_id':str(n)*24,'profile':'offline','environment':'main'}
    (package/'plan.json').write_text(json.dumps(plan),encoding='utf-8');packages.append({'stage':stage,'package':str(package.relative_to(root))})
   value={'packages':packages}
   with patch.object(campaign,'load',return_value=value),patch.object(campaign.subprocess,'run',side_effect=AssertionError('Dryrun must not invoke CLI/provider')):
    result=campaign.run(root/'sealed.json',root,dry_run=True)
   self.assertEqual(result['status'],'DRY_RUN')
   package=root/packages[0]['package'];execution=package/'execution';execution.mkdir();(execution/'submission.json').write_text('{}')
   self.assertEqual([n for n,_ in campaign.plan_steps(package,root)],['collect']);(execution/'submission.json').unlink();(execution/'admission.json').write_text('{}')
   with self.assertRaises(ValueError):campaign.plan_steps(package,root)
 def test_matched_service_onceclaim_and_zero_controller_scope(self):
  from pipeline_v2.deployments.modal_cm4_runtime import matched_service as service
  class Owners:
   def __init__(self):self.rows={}
   def get(self,k):return self.rows.get(k)
   def put(self,k,v,skip_if_exists=False):
    if skip_if_exists and k in self.rows:return False
    self.rows[k]=deepcopy(v);return True
  config=service.launch('a'*64);self.assertEqual(config['max_new_controller_calls'],0);owners=Owners();service.claim(owners,config,'a'*24)
  self.assertEqual(owners.rows[service.GRANT_KEY]['controller_requests'],0)
  with self.assertRaises(RuntimeError):service.claim(owners,config,'a'*24)
  for value in [1,0.0,False]:
   x=deepcopy(config);x['max_new_controller_calls']=value
   with self.subTest(value=value),self.assertRaises(ValueError):service.validate_config(x,'a'*64,service.RUN)
 def test_prepare_checkpoint_restores_recorded_fixture_first_closure_zero_provider(self):
  import sqlite3
  from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints
  events,ctx,key=h.recorded();case='065831.txt'
  with TemporaryDirectory(dir=OUT) as d:
   base=Path(d);work=base/'original/native/session';work.mkdir(parents=True);db=sqlite3.connect(work/'events.sqlite3');db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record TEXT NOT NULL)')
   db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',[(e['seq'],json.dumps({k:v for k,v in e.items() if k!='seq'})) for e in events]);db.commit();db.close()
   marker=b'checkpoint restoration fixture; not a legal model decision';(base/'original/terminal-review.json').write_bytes(marker)
   binding={'bundle_sha256':matched.SOURCE_BUNDLE,'run_id':matched.SOURCE_RUN};cp=Checkpoints(base/'checkpoint',{'work':base/'original'},lambda:None,binding);cp.write('recorded_fixture')
   original_frozen=matched.frozen_survey
   with patch.object(matched,'QUERY',case),patch.object(matched,'SOURCE_REVIEW_SHA',sha256(marker).hexdigest()),patch.object(matched,'frozen_survey',side_effect=lambda events,raw:original_frozen(events,raw,query_case=case)),patch('pipeline_v2.experiments.cm4_modal_runtime.cache_bridge.fresh_compute_bindings',return_value={'embedding':{},'reranker':{}}):
    result=matched.prepare_from_checkpoint(ROOT,base/'checkpoint',base/'target',{'code':{}},source_restore_root=base/'restore')
    repeated=matched.prepare_from_checkpoint(ROOT,base/'checkpoint',base/'target',{'code':{}},source_restore_root=base/'restore')
   self.assertEqual(result,repeated);self.assertEqual(result['query_case'],case);self.assertEqual(result['controller_requests'],0);self.assertEqual((result['pool_limit'],result['review_limit']),(50,10))
   self.assertTrue(result['items']);self.assertFalse((base/'target/rpc').exists());self.assertTrue((base/'restore/work/native/session/events.sqlite3').exists())
   self.assertEqual(result['source_hash'],sha256(h.raw(case)).hexdigest());self.assertEqual(result['source_checkpoint']['binding'],binding)
if __name__=='__main__':unittest.main(verbosity=2)
