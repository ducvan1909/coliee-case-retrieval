"""Independent R3.6a fail-closed fixtures; never calls runtime/provider."""
from pathlib import Path
import copy,hashlib,json,sys,unittest
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_r36_replay.checks import verify_prefix,validate_binding,inspect_budget,isolation,transition_gate,guard_output

def sha(raw):return hashlib.sha256(raw).hexdigest()
def fixture():
 events=[dict(seq=1,kind='run_created',config={'identity':{'query_id':'query-case.txt'}}),dict(seq=2,kind='action_result',action_id='prior',status='success')]
 admission=dict(seq=3,kind='request_admitted',request_id='request-one',cm_context={'need_id':'prior-need'})
 scope=dict(query_case_id='query-case.txt',search_query_id='search-one',need_id='selected-need',request_id='request-one')
 selected=dict(seq=5,kind='action_started',action_id='search-one',request_id='request-one',action={'action':'search_corpus','args':{'_m6_need':{'source_need_id':'selected-need'}}})
 return events,admission,scope,selected

def raw_events(events):return b''.join(json.dumps(e,ensure_ascii=False).encode('utf8')+b'\r\n' for e in events)

class PrefixTests(unittest.TestCase):
 def test_original_bytes_and_admission(self):
  events,admit,_,_=fixture();prefix=raw_events(events);actual,parsed,found=verify_prefix(prefix+raw_events([admit]),2,sha(prefix),3)
  self.assertEqual(actual,prefix);self.assertEqual(parsed,events);self.assertEqual(found,admit)
 def test_wrong_digest(self):
  events,admit,_,_=fixture()
  with self.assertRaises(ValueError):verify_prefix(raw_events(events+[admit]),2,'0'*64,3)
 def test_reserialization_is_not_original_hash(self):
  events,admit,_,_=fixture();original=raw_events(events)
  changed=b''.join(json.dumps(e,separators=(',',':')).encode()+b'\n' for e in events)
  with self.assertRaises(ValueError):verify_prefix(changed+raw_events([admit]),2,sha(original),3)
 def test_missing_event(self):
  events,admit,_,_=fixture();bad=raw_events(events[:1])
  with self.assertRaises(ValueError):verify_prefix(bad+raw_events([admit]),2,sha(bad),3)
 def test_wrong_boundary_kind(self):
  events,admit,_,_=fixture();admit['kind']='request_result';prefix=raw_events(events)
  with self.assertRaises(ValueError):verify_prefix(prefix+raw_events([admit]),2,sha(prefix),3)
 def test_duplicate_or_reordered_event(self):
  events,admit,_,_=fixture()
  for bad in (events+events[-1:],list(reversed(events))):
   raw=raw_events(bad)
   with self.assertRaises(ValueError):verify_prefix(raw+raw_events([admit]),2,sha(raw),3)
 def test_boolean_seq_not_integer(self):
  events,admit,_,_=fixture();events[0]['seq']=True;raw=raw_events(events)
  with self.assertRaises(ValueError):verify_prefix(raw+raw_events([admit]),2,sha(raw),3)
 def test_future_suffix_not_state(self):
  events,admit,_,_=fixture();prefix=raw_events(events);raw=prefix+raw_events([admit,dict(seq=4,kind='future_verdict',value='wrong')]);result=verify_prefix(raw,2,sha(prefix),3)
  self.assertEqual(result[1],events)

class BindingTests(unittest.TestCase):
 def test_selected_need_not_stale_context_need(self):
  events,admit,scope,selected=fixture();self.assertTrue(validate_binding(events,admit,scope,selected))
 def test_missing_selected_action_proof(self):
  events,admit,scope,_=fixture()
  with self.assertRaises(ValueError):validate_binding(events,admit,scope)
 def test_wrong_need_request_query_case_and_scope(self):
  events,admit,scope,selected=fixture()
  for field in ('need_id','request_id','query_case_id','search_query_id'):
   changed=dict(scope);changed[field]='wrong'
   with self.assertRaises(ValueError,msg=field):validate_binding(events,admit,changed,selected)
 def test_cross_sq_selected_action_rejected(self):
  events,admit,scope,selected=fixture();other=copy.deepcopy(selected);other['action_id']='SQ8'
  with self.assertRaises(ValueError):validate_binding(events,admit,scope,other)
 def test_selected_search_must_not_be_in_prefix(self):
  events,admit,scope,selected=fixture()
  with self.assertRaises(ValueError):validate_binding(events+[selected],admit,scope,selected)
 def test_no_identity_proof_rejected(self):
  events,admit,scope,selected=fixture();events[0]['config']={}
  with self.assertRaises(ValueError):validate_binding(events,admit,scope,selected)
 def test_wrong_selected_action_name_rejected(self):
  events,admit,scope,selected=fixture();selected['action']['action']='read_case_passages'
  with self.assertRaises(ValueError):validate_binding(events,admit,scope,selected)
 def test_missing_need_proof_not_fallback(self):
  events,admit,scope,selected=fixture();selected['action']['args']={};admit['cm_context']['need_id']=scope['need_id']
  with self.assertRaises(ValueError):validate_binding(events,admit,scope,selected)

class BudgetAndGateTests(unittest.TestCase):
 def events(self):return [dict(seq=1,kind='request_admitted',request_id='one'),dict(seq=2,kind='request_result',request_id='one',status='success',input_tokens=40,output_tokens=8)]
 def test_spent_request_budget_subtracted(self):
  result=inspect_budget(self.events(),{'max_requests':3});self.assertEqual(result['remaining']['max_requests'],2)
 def test_missing_usage_unknown(self):
  events=self.events();events[-1]['input_tokens']=None;result=inspect_budget(events)
  self.assertIsNone(result['input_tokens']);self.assertIn('input_tokens',result['usage_unknown_fields'])
 def test_budget_exceeded(self):
  with self.assertRaises(ValueError):inspect_budget(self.events(),{'max_requests':0})
 def test_inflight_unknown_preserved(self):
  events=self.events();events[-1]['status']='unknown';self.assertEqual(inspect_budget(events)['request_in_flight'],['one'])
 def test_pending_request_and_action_detected(self):
  events=self.events()+[dict(seq=3,kind='request_admitted',request_id='two'),dict(seq=4,kind='action_started',action_id='pending')];result=inspect_budget(events)
  self.assertEqual(result['request_in_flight'],['two']);self.assertEqual(result['action_in_flight'],['pending'])
 def test_malformed_received_response_completes_attempt(self):
  events=self.events();events[-1].update(status='malformed',received_response=True)
  self.assertEqual(inspect_budget(events)['request_in_flight'],[])
 def test_output_cannot_overlap_source(self):
  source=ROOT/'pipeline_v2/reviews/cm4_r36a_replay/fixture-source'
  for target in (source,source/'child',source.parent):
   with self.assertRaises(ValueError):guard_output(target,[source])
 def test_per_request_output_cap_not_cumulative(self):
  with self.assertRaises(ValueError):inspect_budget(self.events(),{'max_output_tokens':1024})
 def test_missing_native_charged_proof_unknown(self):
  result=inspect_budget(self.events(),{'max_input_tokens':100});self.assertIsNone(result['remaining']['max_input_tokens'])
 def test_simulated_isolation_never_native(self):
  initial={'SQ3':{'conclusions':{'prior':'keep'}},'SQ8':{'prefix':'historical'}};before=copy.deepcopy(initial);result=isolation(initial)
  self.assertEqual(initial,before);self.assertFalse(result['native'])
 def test_transition_gate_absent_ag_or_partial_matrix(self):
  self.assertFalse(transition_gate({'native_engine':'PASS'},'a'*40,'a'*40))
  self.assertFalse(transition_gate({},None,'a'*40))
 def test_gate_requires_same_full_commit_and_all_layers(self):
  matrix={k:'PASS' for k in ('original_prefix','sqlite_lineage','native_engine','authority','accounting','native_isolation','observations','recovery')}
  self.assertFalse(transition_gate(matrix,'a','a'));self.assertFalse(transition_gate(matrix,'a'*40,'b'*40));self.assertTrue(transition_gate(matrix,'a'*40,'a'*40))
  for field in matrix:
   changed=dict(matrix);changed[field]='UNKNOWN';self.assertFalse(transition_gate(changed,'a'*40,'a'*40))

class AcceptanceTests(unittest.TestCase):
 def evidence(self):
  root=Path(__file__).resolve().parent
  matrix=json.loads((root/'MATRIX.json').read_text(encoding='utf8'));engine=json.loads((root/'ENGINE_MATRIX.json').read_text(encoding='utf8'))
  return matrix['scopes'][0],engine
 def test_missing_budget_cap_not_assumed_unlimited(self):
  from pipeline_v2.experiments.cm4_r36_replay.acceptance import evaluate_scope
  scope,engine=self.evidence()
  for row in engine['sessions']:row['budget'].pop('max_requests',None)
  self.assertEqual(evaluate_scope(scope,engine,{})['layers']['accounting']['status'],'UNKNOWN')
 def test_wrong_negative_names_cannot_promote_authority(self):
  from pipeline_v2.experiments.cm4_r36_replay.acceptance import evaluate_scope
  scope,engine=self.evidence()
  for row in engine['sessions']:row['native_source_gate_negative_tests']={str(i):'PASS_REJECTED' for i in range(4)}
  self.assertEqual(evaluate_scope(scope,engine,{})['layers']['authority']['status'],'UNKNOWN')
 def test_partial_isolation_not_complete(self):
  from pipeline_v2.experiments.cm4_r36_replay.acceptance import evaluate_scope
  scope,engine=self.evidence()
  self.assertEqual(evaluate_scope(scope,engine,{'all_reverse_and_physical_isolation_checks_pass':True,'complete':True,'sessions':[]})['layers']['native_isolation']['status'],'UNKNOWN')

 def test_isolation_global_flags_cannot_replace_mutation_proof(self):
  from pipeline_v2.experiments.cm4_r36_replay.acceptance import evaluate_scope
  scope,engine=self.evidence()
  sessions=[dict(scope=r['scope'],variant=r['variant'],status='PASS',forward_reverse_equal={k:True for k in ('initial_state_sha256','initial_context_sha256','after_context_sha256','candidate_ids')}) for r in engine['sessions']]
  result=evaluate_scope(scope,engine,dict(complete=True,all_reverse_and_physical_isolation_checks_pass=True,sessions=sessions))
  self.assertEqual(result['layers']['native_isolation']['status'],'UNKNOWN')
 def test_isolation_missing_comparison_cannot_pass(self):
  from pipeline_v2.experiments.cm4_r36_replay.acceptance import evaluate_scope
  scope,engine=self.evidence()
  sessions=[dict(scope=r['scope'],variant=r['variant'],status='PASS') for r in engine['sessions']]
  mutation=dict(status='PASS',mutated_native_fixture_db_changed=True,other_five_native_databases_and_all_prefixes_unchanged=True,parent_ledgers_unchanged=True)
  result=evaluate_scope(scope,engine,dict(complete=True,all_reverse_and_physical_isolation_checks_pass=True,sessions=sessions,mutation_probe=mutation))
  self.assertEqual(result['layers']['native_isolation']['status'],'UNKNOWN')

if __name__=='__main__':unittest.main(verbosity=2)
