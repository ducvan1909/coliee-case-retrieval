"""Independent policy/state unit checks; supplemental literal fixtures, no provider."""
import copy,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner.action_policy import choose,PolicyBlocked

def prepared(names,payload=None):
 fields={'open_candidate_passages':{'candidate_ref':{'type':'string','enum':['done','todo']}},'show_context_page':{'page_ref':{'type':'string','enum':['next']}},'return_to_candidates':{'reason':{'type':'string'}},'conclude_search_query':{'reason':{'type':'string'}},'read_query_citation_context':{'target_ref':{'type':'string','enum':['read1','read2']}},'conclude_candidate':{'citation_relation':{'type':'string','enum':['cites_other','unresolved']},'reason':{'type':'string'}}}
 return dict(payload={'m6':payload or {}},manifest={'schema':{'anyOf':[{'properties':{'action':{'const':n},'args':{'properties':fields[n],'required':list(fields[n])}}} for n in names]}})
class PolicyTests(unittest.TestCase):
 def test_pending_card_not_first_completed(self):
  p=prepared(['open_candidate_passages'],{'cm_page':{'candidates':[{'candidate_ref':'done','review_complete':True},{'candidate_ref':'todo','review_complete':False}]}});self.assertEqual(choose(p,[])['args']['candidate_ref'],'todo')
 def test_unseen_page(self):self.assertEqual(choose(prepared(['show_context_page'],{'candidate_navigation':{'next_unseen_page':'next'}}),[])['action'],'show_context_page')
 def test_final_candidate_returns(self):self.assertEqual(choose(prepared(['return_to_candidates'],{'cm_context':{'candidate_id':'candidate'},'candidate_progress':{'conclusion_status':'final'}}),[])['action'],'return_to_candidates')
 def test_unresolved_only_no_semantic_label(self):self.assertEqual(choose(prepared(['conclude_candidate'],{'cm_context':{'candidate_id':'candidate'}}),[])['args']['citation_relation'],'unresolved')
 def test_used_read_moves_to_unused(self):
  p=prepared(['read_query_citation_context'],{'cm_context':{'candidate_id':'candidate'}});self.assertEqual(choose(p,[{'action':'read_query_citation_context','args':{'target_ref':'read1'}}])['args']['target_ref'],'read2')
 def test_exhausted_reads_block_without_new_action(self):
  p=prepared(['read_query_citation_context'],{'cm_context':{'candidate_id':'candidate'}})
  with self.assertRaises(PolicyBlocked):choose(p,[{'action':'read_query_citation_context','args':{'target_ref':r}} for r in ('read1','read2')])
 def test_terminal_only_if_native_offers(self):self.assertEqual(choose(prepared(['conclude_search_query']),[])['action'],'conclude_search_query')
 def test_no_mutation(self):
  p=prepared(['conclude_search_query']);old=copy.deepcopy(p);choose(p,[]);self.assertEqual(p,old)
class SnapshotTests(unittest.TestCase):
 def setUp(self):
  from pipeline_v2.experiments.context_manager_v2.tests.test_citation_contract import CitationContractTests
  from pipeline_v2.experiments.context_manager_v2 import query_review
  self.temp=tempfile.TemporaryDirectory(prefix='r36b1-unit-');self.t=CitationContractTests();self.engine,_=self.t.make(self.temp.name);self.query=query_review.active(self.engine._events(),self.engine.context());self.desc={'prefix_last_seq':0,'scope':{'query_case_id':self.engine.harness.identity.query_id,'search_query_id':self.query['query_id'],'need_id':self.query['need_id']}};self.obs={'hits':[{'case_id':c} for c in self.query['candidate_ids']]}
 def tearDown(self):self.temp.cleanup()
 def snapshot(self):
  from pipeline_v2.experiments.cm4_r36_runner.native_worker import native_snapshot
  return native_snapshot(self.engine._events(),self.desc,'synthetic-session',self.obs)
 def test_all_candidates_accounted_pending(self):
  s=self.snapshot();self.assertEqual(len(s['candidate_rows']),2);self.assertTrue(all(r['status']=='PENDING' for r in s['candidate_rows']));self.assertFalse(s['query_concluded'])
 def test_native_final_unresolved_is_recorded_not_skipped(self):
  frozen,roles=self.t.freeze(self.engine,status='unbound',empty_identity=True);self.t.finish(self.engine,frozen,roles,'unresolved');s=self.snapshot();self.assertEqual([r['status'] for r in s['candidate_rows']].count('CONCLUDED'),1);self.assertFalse(s['query_concluded'])
 def test_wrong_need_not_relabelled(self):
  self.desc['scope']['need_id']='wrong'
  with self.assertRaises(ValueError):self.snapshot()
if __name__=='__main__':unittest.main(verbosity=2)
