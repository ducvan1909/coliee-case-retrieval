"""Regression of unchanged legacy comparator; synthetic witnesses only."""
import copy,hashlib,importlib.util,json,pathlib,tempfile,unittest
HERE=pathlib.Path(__file__).resolve().parent
LEGACY=HERE.parent/'compare_parity.py'
spec=importlib.util.spec_from_file_location('unchanged_legacy_comparator',LEGACY)
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

class LegacyComparatorRegressionTests(unittest.TestCase):
 def setup_group(self,base):
  freeze=HERE.parent/'mailbox_cleanup_fix/CODE_FREEZE.json'
  frozen=json.loads(freeze.read_bytes());catalog=json.loads((HERE.parents[2]/'experiments/cm4_r36_runner/approved.json').read_bytes())
  left=base/'left';right=base/'right';left.mkdir();right.mkdir()
  for desc in catalog:
   sid=hashlib.sha256(json.dumps(desc,sort_keys=True,separators=(',',':')).encode()).hexdigest()
   rows=[dict(session_id=sid,candidate_case_id='candidate-'+str(i)+'.txt',query_case_id=desc['scope']['query_case_id'],search_query_id=desc['scope']['search_query_id'],need_id=desc['scope']['need_id'],variant=desc['variant'],status='PENDING',citation_relation=None) for i in range(desc['candidate_visits'])]
   step={k:'same-'+k for k in old.STEP_FIELDS};step.update(step=1,event_count=desc['prefix_last_seq']+6)
   value=dict(profile='R36B2_READ_ONLY_NATIVE_PARITY_WITNESS',status='PASS',session_id=sid,scope=desc['scope'],variant=desc['variant'],runtime=desc['runtime'],prefix_sha256=desc['prefix_sha256'],prefix_last_seq=desc['prefix_last_seq'],candidate_rows=rows,workflow_terminal=False,historical_usage=desc['inherited_usage'],steps=[step],normalization={'fields':['at_utc']},provenance=dict(code_pins=frozen['code'],code_freeze_sha256=hashlib.sha256(freeze.read_bytes()).hexdigest(),collector_sha256=hashlib.sha256((HERE.parent/'collect_native_session.py').read_bytes()).hexdigest(),stability='COORDINATOR_OPERATION_OWNER_LEASES_HELD_AND_END_DB_REGISTRY_RECHECK',root_manifest_sha256='raw-manifest',root_seal_sha256='raw-seal'))
   for target in (left,right):(target/(sid+'.json')).write_text(json.dumps(value),encoding='utf-8')
  return left,right,freeze
 def mutate(self,directory,fn):
  path=sorted(directory.glob('*.json'))[0];value=json.loads(path.read_bytes());fn(value);path.write_text(json.dumps(value),encoding='utf-8')
 def test_unchanged_old_comparator_detects_exact_two_derived_hash_differences(self):
  with tempfile.TemporaryDirectory(prefix='r36b21-oldcmp-') as tmp:
   left,right,freeze=self.setup_group(pathlib.Path(tmp));self.assertEqual(old.compare(left,right,1,freeze)['status'],'PASS')
   for path in right.glob('*.json'):
    value=json.loads(path.read_bytes());value['steps'][0]['full_state_semantic_sha256']='different-derived-state';value['steps'][0]['normalized_events_sha256']='different-derived-events';path.write_text(json.dumps(value),encoding='utf-8')
   result=old.compare(left,right,1,freeze);self.assertEqual(result['status'],'FAIL');self.assertEqual(len(result['matched_steps']),6);self.assertEqual(len(result['differences']),6)
   for diff in result['differences']:self.assertEqual(set(diff['different']),{'full_state_semantic_sha256','normalized_events_sha256'})
 def test_semantic_step_changes_still_fail_legacy_comparator(self):
  for field in ('payload_sha256','canonical_evidence_sha256','aliases_sha256','action','canonical_action_sha256','input_tokens','output_tokens','reservation','candidate_conclusions_semantic_sha256','usage_semantic_sha256','delivered','current_records_semantic_sha256'):
   with self.subTest(field=field),tempfile.TemporaryDirectory(prefix='r36b21-oldcmp-') as tmp:
    left,right,freeze=self.setup_group(pathlib.Path(tmp));self.mutate(right,lambda v:v['steps'][0].update({field:'tampered'}));self.assertEqual(old.compare(left,right,1,freeze)['status'],'FAIL')
 def test_missing_fields_and_duplicate_steps_remain_fail(self):
  for action in ('missing','duplicate'):
   with self.subTest(action=action),tempfile.TemporaryDirectory(prefix='r36b21-oldcmp-') as tmp:
    left,right,freeze=self.setup_group(pathlib.Path(tmp))
    if action=='missing':self.mutate(right,lambda v:v['steps'][0].pop('payload_sha256'))
    else:self.mutate(right,lambda v:v['steps'].append(copy.deepcopy(v['steps'][0])))
    self.assertEqual(old.compare(left,right,1,freeze)['status'],'FAIL')

if __name__=='__main__':unittest.main()
