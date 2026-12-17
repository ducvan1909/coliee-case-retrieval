"""Small mock reproductions for the B2 compatibility fixes."""
import copy
import tempfile
import unittest
from pathlib import Path
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,validate,text_hash
from pipeline_v2.experiments.cm4_controlled_rerank.engine import execute,signature,physical_forecast
ROOT=Path(__file__).resolve().parents[4]
class B2CompatibilityTests(unittest.TestCase):
    def bundle(self):
        return read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/bundle.json')
    def test_context_required_before_any_send(self):
        b=self.bundle(); b['context_enabled']=True
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'run'
            with self.assertRaisesRegex(ValueError,'Required paired arms'):
                execute(b,root)
            self.assertFalse(root.exists())
    def test_default_two_arms_unchanged(self):
        validate(self.bundle())
    def test_lineage_is_part_of_cache_signature(self):
        b=self.bundle(); a=b['arms'][0]
        for key in ('original_preparation_binding','admission_sha256','new_mapping_status'):
            changed=copy.deepcopy(a);changed[key]='different'
            self.assertNotEqual(signature(a,b),signature(changed,b))
    def test_physical_forecast_matches_mock_accounting_and_order(self):
        for reverse in (False,True):
            b=self.bundle();b['reuse_identical']=True;b['context_enabled']=True
            arms=[]
            for base in b['arms'][::2]:
                for variant in ('BASELINE','PROPOSITION','CONTEXT'):
                    a=copy.deepcopy(base);a['variant']=variant;arms.append(a)
            b['arms']=list(reversed(arms)) if reverse else arms
            forecast=physical_forecast(b)
            self.assertEqual(forecast['physical_requests'],2);self.assertEqual(forecast['expected_aliases'],4)
            with tempfile.TemporaryDirectory() as d:
                actual=execute(b,Path(d)/'run')
                self.assertEqual(actual['cache_hits'],4)
                for key,value in forecast['reservations'].items():
                    self.assertEqual(actual['reserved'][key],value)
    def test_failed_safe_prior_cannot_be_forecast_as_alias(self):
        b=self.bundle();b['reuse_identical']=True
        for a in b['arms']:
            a['query']='same';a['query_sha256']=text_hash('same')
        from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id
        first,second=b['arms'][:2]
        journal=[{'logical':logical_id(first,b['scorer']),'state':'SUCCESS'},
                 {'logical':logical_id(second,b['scorer']),'state':'FAILED_SAFE'}]
        result=physical_forecast(b,journal,{logical_id(first,b['scorer'])})
        self.assertEqual(result['reservations']['retries'],1)
        self.assertEqual(result['physical_requests'],2)

    def test_importer_rejects_search_query_missing_all_input_rows(self):
        import json
        import subprocess
        import sys
        from pipeline_v2.experiments.cm4_controlled_rerank.importer import load
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'fixture'
            subprocess.run([sys.executable, '-B', str(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/make_import_fixture.py'),
                            '--output-dir', str(root)], cwd=ROOT, check=True, capture_output=True)
            path = root/'inputs.jsonl'
            rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
            missing = rows[0]['search_query_id']
            path.write_text(''.join(json.dumps(row)+'\n' for row in rows
                                    if row['search_query_id'] != missing), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'coverage differs'):
                load(root/'history.jsonl', path, root/'inputs.jsonl.sidecar.jsonl',
                     root/'bindings.jsonl', root/'data/task1_train_files_2026/cases',
                     read(root/'config.json'))


    def test_ag_part_b_schema_with_duplicate_text_and_rich_metadata(self):
        import json
        import subprocess
        import sys
        from hashlib import sha256
        from pipeline_v2.agent_harness.contracts import fingerprint
        from pipeline_v2.experiments.cm4_controlled_rerank.importer import load
        from pipeline_v2.reviews.cm4_quality_r2_7b.adapter import export
        from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import run
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'fixture'
            subprocess.run([sys.executable, '-B', str(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/make_import_fixture.py'),
                            '--output-dir', str(root)], cwd=ROOT, check=True, capture_output=True)
            locators = [json.loads(line) for line in (root/'bindings.jsonl').read_text(encoding='utf-8').splitlines()]
            for locator in locators:
                prep_path = Path(locator['prepared_path'])
                prepared = read(prep_path)
                prepared.pop('binding')
                prepared.update(branch_records=[], case_order=[p['case_id'] for p in prepared['passages']],
                                case_scores={}, missing=[], pool_limit=50,
                                query_case=locator['query_case_id'], review_limit=10, version='synthetic-prepared')
                for passage in prepared['passages']:
                    passage.update(open_ref=passage['hit_ref'], origins=['synthetic-branch'],
                                   preview='Synthetic metadata ignored by scorer')
                prepared['binding'] = fingerprint(prepared)
                prep_path.write_text(json.dumps(prepared), encoding='utf-8')
                locator['prepared_binding'] = prepared['binding']
                admission_path = Path(locator['admission_path'])
                admission = read(admission_path)
                admission.update(admitted_at='SYNTHETIC', component='reranker',
                                 payload_sha256=fingerprint(admission['payload']),
                                 reservation={'pairs':len(prepared['documents'])})
                admission_path.write_text(json.dumps(admission), encoding='utf-8')
                locator['admission_sha256'] = sha256(admission_path.read_bytes()).hexdigest()
            bindings = root/'rich-bindings.jsonl'
            bindings.write_text(''.join(json.dumps(x)+'\n' for x in locators), encoding='utf-8')
            history = root/'rich-history.jsonl'
            self.assertEqual(export(bindings, root, history)['ready'], 2)
            inputs = root/'rich-inputs.jsonl'
            run(history, inputs, root/'rich-report.json')
            config = read(root/'config.json'); config['context_enabled'] = True
            def imported():
                return load(history, inputs, root/'rich-inputs.jsonl.sidecar.jsonl',
                            bindings, root/'data/task1_train_files_2026/cases', config)
            bundle = imported()
            self.assertEqual(len(bundle['arms']), 6)
            for arm in bundle['arms']:
                locator = next(x for x in locators if x['search_query_id'] == arm['search_query_id'])
                prepared = read(locator['prepared_path'])
                self.assertEqual(arm['documents'], prepared['documents'])
                self.assertEqual([p['document_index'] for p in arm['passages']], list(range(len(arm['documents']))))
                self.assertEqual([(p['hit_ref'],p['case_rank']) for p in arm['passages']],
                                 [(p['hit_ref'],p['case_rank']) for p in prepared['passages']])
                self.assertEqual(arm['documents'][1],arm['documents'][2])
                self.assertNotEqual(arm['passages'][1]['hit_ref'],arm['passages'][2]['hit_ref'])
                self.assertEqual(arm['historical_mapping_status'],'UNKNOWN')
                self.assertEqual(arm['new_mapping_status'],'VERIFIED_PRE_SEND')
            original = inputs.read_text(encoding='utf-8')
            for mutation in ('query','documents'):
                rows = [json.loads(line) for line in original.splitlines()]
                if mutation == 'query':
                    rows[0]['rerank_query'] += ' drift'
                else:
                    rows[0]['documents_sha256'] = '0'*64
                inputs.write_text(''.join(json.dumps(x)+'\n' for x in rows), encoding='utf-8')
                with self.assertRaises(ValueError):
                    imported()
            inputs.write_text(original, encoding='utf-8')

if __name__=='__main__':unittest.main()
