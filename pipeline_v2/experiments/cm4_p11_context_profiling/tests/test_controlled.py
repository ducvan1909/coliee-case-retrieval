"""Small controlled benchmark acceptance only; no full sweep."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
import unittest
from pipeline_v2.experiments.cm4_p11_context_profiling.controlled import matrix,build_matrix,validate_matrix,run_matrix,summarize_matrix,seal
from pipeline_v2.experiments.cm4_p11_context_profiling.replay import write_json

class ControlledTests(unittest.TestCase):
 def setUp(self):
  self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def plan(self):
  value=matrix(self.root/'matrix',seed=17,repeats=1)
  # Tiny fixture acceptance uses the bootstrap boundary, not the full AG sweep.
  value['points']=[value['points'][0]];value['points'][0]['controls']['event_target']=13
  write_json(self.root/'matrix/MATRIX.json',value);seal(self.root/'matrix')
  return self.root/'matrix/MATRIX.json'
 def test_matrix_is_ofat_metadata_only(self):
  value=matrix(self.root/'matrix')
  self.assertEqual(len(value['points']),31)
  self.assertEqual(value['fixed_policy']['input_cap'],8500)
  self.assertFalse((self.root/'matrix/events.json').exists())
  self.assertEqual(value['repeats'],5)
 def test_small_reference_pair_parity_and_old_profiler_observations(self):
  plan=self.plan();value=build_matrix(plan,self.root/'fixtures',points=['reference-review'])
  self.assertEqual(value['points'][0]['status'],'SUPPORTED')
  self.assertEqual(value['points'][0]['actual']['event_count'],13)
  self.assertEqual(validate_matrix(self.root/'fixtures/FIXTURES.json')['status'],'VALID')
  result=run_matrix(self.root/'fixtures/FIXTURES.json',self.root/'runs',repeats=1,allocation=True)
  self.assertEqual(result['points'][0]['status'],'PASS')
  profile=json.loads((self.root/'runs/reference-review/report.json').read_bytes())
  self.assertEqual(profile['samples'][0]['parity']['status'],'PASS')
  self.assertGreater(len(profile['samples'][0]['baseline']['native_token_observations']),0)
  self.assertEqual(profile['samples'][0]['baseline']['controlled_observed']['input_cap'],8500)
  summary=summarize_matrix([self.root/'runs/RUNS.json'],self.root/'summary')
  self.assertEqual(summary['points'][0]['valid_samples'],1)
 def test_seed_sources_projection_reproducible_without_event_rewrites(self):
  plan=self.plan();a=build_matrix(plan,self.root/'first');b=build_matrix(plan,self.root/'second')
  self.assertEqual(a['points'][0]['controls'],b['points'][0]['controls'])
  self.assertEqual(a['points'][0]['actual']['active_projection_sha256'],b['points'][0]['actual']['active_projection_sha256'])
  self.assertEqual(a['points'][0]['actual']['evidence_bytes'],b['points'][0]['actual']['evidence_bytes'])
 def test_unsupported_cold_review_and_corrupt_counts(self):
  plan=self.plan();value=json.loads(plan.read_bytes());value['points'][0]['controls']['lifecycle']='cold';write_json(plan,value);seal(plan.parent)
  fixture=build_matrix(plan,self.root/'unsupported')
  self.assertEqual(fixture['points'][0]['status'],'UNSUPPORTED')
  self.assertIn('Cold',fixture['points'][0]['reason'])
 def test_source_hash_corruption_is_invalid(self):
  plan=self.plan();fixture=build_matrix(plan,self.root/'fixtures');spec=self.root/'fixtures'/fixture['points'][0]['spec']
  value=json.loads(spec.read_bytes());value['artifacts']['events.json']='0'*64;write_json(spec,value)
  self.assertEqual(validate_matrix(self.root/'fixtures/FIXTURES.json')['status'],'INVALID')

 def test_small_history_series_preserves_stable_projection_and_grows_catalog(self):
  matrix(self.root/'matrix',seed=17,repeats=1)
  selected=['events-'+family+'-'+str(level) for family in ('stable_state','growing_state') for level in (50,100)]
  value=build_matrix(self.root/'matrix/MATRIX.json',self.root/'fixtures',points=selected)
  rows={row['point_id']:row for row in value['points']}
  for row in rows.values():self.assertEqual(row['status'],'SUPPORTED',row.get('reason'))
  self.assertEqual(rows[selected[0]]['actual']['active_projection_sha256'],rows[selected[1]]['actual']['active_projection_sha256'])
  self.assertGreater(rows[selected[3]]['actual']['catalog_records'],rows[selected[2]]['actual']['catalog_records'])
  self.assertGreater(rows[selected[3]]['actual']['catalog_span_bytes'],rows[selected[2]]['actual']['catalog_span_bytes'])
  self.assertNotEqual(rows[selected[3]]['actual']['active_projection_sha256'],rows[selected[2]]['actual']['active_projection_sha256'])
 def test_selected_run_does_not_validate_unselected_fixture(self):
  plan=self.plan();value=json.loads(plan.read_bytes());second=deepcopy(value['points'][0]);second['point_id']='unselected';value['points'].append(second);write_json(plan,value);seal(plan.parent)
  built=build_matrix(plan,self.root/'fixtures');bad=self.root/'fixtures'/built['points'][1]['spec'];bad.write_text('{}')
  self.assertEqual(validate_matrix(self.root/'fixtures/FIXTURES.json',points=['reference-review'])['status'],'VALID')
  self.assertEqual(validate_matrix(self.root/'fixtures/FIXTURES.json')['status'],'INVALID')
 def test_resealed_count_corruption_and_seed_mismatch_rejected(self):
  plan=self.plan();built=build_matrix(plan,self.root/'fixtures');built['points'][0]['actual']['evidence_bytes']+=1
  write_json(self.root/'fixtures/FIXTURES.json',built);seal(self.root/'fixtures')
  self.assertEqual(validate_matrix(self.root/'fixtures/FIXTURES.json')['status'],'INVALID')
  value=json.loads(plan.read_bytes());value['points'][0]['controls']['seed']+=1;write_json(plan,value);seal(plan.parent)
  with self.assertRaisesRegex(ValueError,'Seed mismatch'):build_matrix(plan,self.root/'bad-seed')
 def test_unsupported_retains_partial_accounting(self):
  from unittest.mock import patch
  from pipeline_v2.experiments.cm4_p11_context_profiling.controlled_fixture import UnsupportedPoint,bootstrap
  def fail(engine,controls):
   bootstrap(engine,controls)
   raise UnsupportedPoint('controlled recipe exhausted')
  plan=self.plan()
  with patch('pipeline_v2.experiments.cm4_p11_context_profiling.controlled.build_history',fail):built=build_matrix(plan,self.root/'fixtures')
  row=built['points'][0];self.assertEqual(row['status'],'UNSUPPORTED');self.assertEqual(row['actual']['event_count'],13)
  self.assertGreater(row['actual']['fixture_setup_prepare_calls'],0);self.assertTrue(Path(row['partial_events']).is_file());self.assertTrue(row['errors'])

 def test_cold_after_reference_has_no_inherited_tuning_attempts(self):
  plan=self.plan();value=json.loads(plan.read_bytes());cold=deepcopy(value['points'][0]);cold['point_id']='cold-after-reference';cold['controls']['lifecycle']='cold';value['points'].append(cold);write_json(plan,value);seal(plan.parent)
  built=build_matrix(plan,self.root/'fixtures')
  self.assertEqual(built['points'][0]['status'],'SUPPORTED')
  self.assertEqual(len(built['points'][0]['tuning_attempts']),1)
  self.assertGreater(built['points'][0]['actual']['fixture_setup_prepare_calls'],0)
  self.assertEqual(built['points'][1]['status'],'UNSUPPORTED')
  self.assertEqual(built['points'][1]['tuning_attempts'],[])
  self.assertIsNone(built['points'][1]['actual'])

 def test_validate_cli_invalid_checksum_and_schema_exit_two(self):
  import subprocess,sys
  matrix(self.root/'matrix',repeats=1);path=self.root/'matrix/MATRIX.json'
  original=path.read_bytes();path.write_bytes(original+b' ')
  def invoke():return subprocess.run([sys.executable,'-B','-m','pipeline_v2.experiments.cm4_p11_context_profiling','validate-matrix','--fixtures',str(path)],capture_output=True,text=True)
  bad=invoke();self.assertEqual(bad.returncode,2);self.assertEqual(json.loads(bad.stdout)['status'],'INVALID');self.assertNotIn('Traceback',bad.stderr)
  value=json.loads(original);value['version']='invalid-schema';write_json(path,value);seal(path.parent)
  bad=invoke();self.assertEqual(bad.returncode,2);self.assertEqual(json.loads(bad.stdout)['status'],'INVALID');self.assertIn('schema invalid',json.loads(bad.stdout)['reason']);self.assertNotIn('Traceback',bad.stderr)

if __name__=='__main__':unittest.main()
