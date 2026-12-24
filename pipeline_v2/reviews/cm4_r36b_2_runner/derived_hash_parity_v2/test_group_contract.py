"""Pure 24-witness/42-pair contract fixtures, never AG/root collection."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import verify_all as tool
from verify_session import fp
import test_comparator_regression as regression
old=regression.old;HERE=regression.HERE

class GroupContractTests(unittest.TestCase):
 def fixture(self,base):
  helper=regression.LegacyComparatorRegressionTests('test_unchanged_old_comparator_detects_exact_two_derived_hash_differences');left,right,freeze=helper.setup_group(base)
  catalog=json.loads((HERE.parents[2]/'experiments/cm4_r36_runner/approved.json').read_bytes());groups={}
  for backend,directory in [('cold',left),('warm',right)]:
   for schedule,count in [('contiguous',4),('alternating',3)]:
    values={}
    for path in directory.glob('*.json'):
     witness=json.loads(path.read_bytes());sid=witness['session_id'];template=witness['steps'][0];witness['steps']=[];new_steps=[]
     for i in range(1,count+1):
      step=copy.deepcopy(template);step.update(step=i,native_request_id='request-'+str(i),registry_attempt_id='attempt-'+str(i),native_head=fp([backend,sid,i]),event_count=witness['prefix_last_seq']+2+4*i,full_state_semantic_sha256=backend+'-old-state',normalized_events_sha256=backend+'-old-events');witness['steps'].append(step)
      new_steps.append(dict(step=i,native_request_id=step['native_request_id'],registry_attempt_id=step['registry_attempt_id'],event_count=step['event_count'],raw_events_sha256=step['native_head'],raw_full_state_v2_sha256=fp([backend,'state',sid,i]),normalized_events_v2_sha256=fp(['events',sid,i]),full_state_v2_sha256=fp(['state',sid,i]),legacy_full_state_sha256=step['full_state_semantic_sha256'],legacy_events_sha256=step['normalized_events_sha256']))
     new=dict(profile='DERIVED_HASH_PARITY_V2_WITNESS',status='PASS',session_id=sid,scope=witness['scope'],variant=witness['variant'],runtime=witness['runtime'],prefix_sha256=witness['prefix_sha256'],prefix_last_seq=witness['prefix_last_seq'],candidate_rows=copy.deepcopy(witness['candidate_rows']),steps=new_steps,old_witness_object_sha256=fp(witness),freeze_sha256=witness['provenance']['code_freeze_sha256'])
     values[sid]=(witness,new)
    groups[backend+'_'+schedule]=values
  return groups,dict(SESSION_FIELDS=old.SESSION_FIELDS,STEP_FIELDS=old.STEP_FIELDS),catalog
 def target(self,g):return g['warm_contiguous'][sorted(g['warm_contiguous'])[0]]
 def test_all42_pair_derived_hashes_recomputed_not_removed(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp));pairs=tool.compare_groups(g,f,c);self.assertEqual(len(pairs),42);self.assertTrue(all(x['status']=='PASS' for x in pairs));self.assertTrue(all(set(x['old_differences'])==tool.DERIVED for x in pairs))
 def test_both_new_semantic_hashes_are_required_to_match(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for field in ('normalized_events_v2_sha256','full_state_v2_sha256'):
    value=copy.deepcopy(g);self.target(value)[1]['steps'][0][field]='bad';self.assertTrue(any(x['status']=='FAIL' for x in tool.compare_groups(value,f,c)))
 def test_old_semantic_mutations_never_disappear(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for field in ('payload_sha256','canonical_evidence_sha256','aliases_sha256','action','input_tokens','reservation','candidate_conclusions_semantic_sha256','usage_semantic_sha256'):
    value=copy.deepcopy(g);a,n=self.target(value);a['steps'][0][field]='changed';n['old_witness_object_sha256']=fp(a)
    with self.subTest(field=field):self.assertTrue(any(p['status']=='FAIL' for p in tool.compare_groups(value,f,c)))
 def test_missing_required_fields_on_both_sides_fail(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp));sid=sorted(g['warm_contiguous'])[0]
   for field in ('workflow_terminal','historical_usage'):
    value=copy.deepcopy(g)
    for backend in ('cold','warm'):
     a,n=value[backend+'_contiguous'][sid];a.pop(field);n['old_witness_object_sha256']=fp(a)
    with self.subTest(field=field),self.assertRaises(ValueError):tool.compare_groups(value,f,c)
 def test_new_witness_wrong_session_profile_or_status_fails(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for field in ('session_id','profile','status','freeze_sha256','old_witness_object_sha256'):
    value=copy.deepcopy(g);self.target(value)[1][field]='wrong'
    with self.subTest(field=field),self.assertRaises(ValueError):tool.compare_groups(value,f,c)
 def test_wrong_new_request_endpoint_and_proof_bindings_fail(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for field in ('native_request_id','registry_attempt_id','event_count','raw_events_sha256','legacy_full_state_sha256','legacy_events_sha256'):
    value=copy.deepcopy(g);self.target(value)[1]['steps'][0][field]='wrong'
    with self.subTest(field=field),self.assertRaises(ValueError):tool.compare_groups(value,f,c)
 def test_reordered_duplicate_missing_steps_fail(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for case in ('missing','duplicate','reordered'):
    value=copy.deepcopy(g);steps=self.target(value)[1]['steps']
    if case=='missing':steps.pop()
    elif case=='duplicate':steps[1]=copy.deepcopy(steps[0])
    else:steps[0],steps[1]=steps[1],steps[0]
    with self.subTest(case=case),self.assertRaises(ValueError):tool.compare_groups(value,f,c)
 def test_candidate_scope_or_duplicate_keys_fail(self):
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   g,f,c=self.fixture(Path(tmp))
   for case in ('scope','duplicate'):
    value=copy.deepcopy(g);a,n=self.target(value)
    if case=='scope':a['candidate_rows'][0]['need_id']='wrong'
    else:a['candidate_rows'][1]['candidate_case_id']=a['candidate_rows'][0]['candidate_case_id']
    n['candidate_rows']=copy.deepcopy(a['candidate_rows']);n['old_witness_object_sha256']=fp(a)
    with self.subTest(case=case),self.assertRaises(ValueError):tool.compare_groups(value,f,c)
 def test_frozen_comparator_constants_are_loaded_without_module_execution(self):
  repo=HERE.parents[3];fields=tool.load_comparator(repo,'563de0f42e404d0970d91ab643f23a7fefb1b15c')
  self.assertEqual(fields,{'STEP_FIELDS':old.STEP_FIELDS,'SESSION_FIELDS':old.SESSION_FIELDS})
 def test_unknown_frozen_comparator_source_is_blocked_before_execution(self):
  with patch.object(tool.subprocess,'check_output',return_value=b'raise AssertionError("must not execute")'):
   with self.assertRaises(ValueError):tool.load_comparator(HERE,'563de0f42e404d0970d91ab643f23a7fefb1b15c')
 def test_existing_output_failure_does_not_overwrite_checkpoint(self):
  import sys
  with tempfile.TemporaryDirectory(prefix='b21-groups-') as tmp:
   root=Path(tmp);out=root/'old';out.mkdir();p=out/'CHECKPOINT.json';p.write_bytes(b'{"status":"PREEXISTING_PASS"}');before=p.read_bytes()
   argv=['verify_all','--ag-package',str(root),'--freeze',str(root/'unused.json'),'--source-repo',str(root),'--output',str(out)]
   with patch.object(tool,'HERE',root),patch.object(sys,'argv',argv),self.assertRaises(ValueError):tool.main()
   self.assertEqual(p.read_bytes(),before)

if __name__=='__main__':unittest.main()
