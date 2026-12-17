import copy, json, os, sqlite3, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import validate, read, logical_id
from pipeline_v2.experiments.cm4_controlled_rerank.engine import execute, collect, status
from pipeline_v2.experiments.cm4_controlled_rerank.evaluation import evaluate
from pipeline_v2.experiments.cm4_controlled_rerank.transport import durable, MockTransport, SafeFailure
ROOT = Path(__file__).resolve().parents[4]
FIXTURE = ROOT / 'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures'

class HarnessTests(unittest.TestCase):

    def bundle(self):
        return read(FIXTURE / 'bundle.json')

    def test_success_resume_and_evaluate(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            first = execute(b, root)
            second = execute(b, root)
            self.assertEqual(len(first['attempts']), len(second['attempts']))
            self.assertEqual(first['inflight'], 0)
            result = evaluate(b, root, FIXTURE / 'gold.json')
            self.assertTrue(result['cohorts'])
            self.assertFalse(any((r.get('eligible_quality_gain') for r in result['cohorts'])))

    def test_invalid_score_unknown_barrier(self):
        for score in (True,):
            b = self.bundle()
            b['mock_plan'] = {'BASELINE': {'scores': [score] * len(b['arms'][0]['documents'])}}
            with tempfile.TemporaryDirectory() as d:
                root = Path(d) / 'run'
                with self.assertRaises(Exception):
                    execute(b, root)
                self.assertEqual(status(b, root)['inflight'], 1)
                with self.assertRaises(ValueError):
                    execute(b, root)
                self.assertEqual(len(status(b, root)['attempts']), 1)

    def test_timeout_no_resubmit(self):
        b = self.bundle()
        b['mock_plan'] = {'BASELINE': {'fault': 'timeout_after_send'}}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with self.assertRaises(TimeoutError):
                execute(b, root)
            with self.assertRaises(ValueError):
                execute(b, root)
            self.assertEqual(status(b, root)['submitted'], 1)
            with self.assertRaises(ValueError):
                collect(b, root)
            self.assertEqual(len(status(b, root)['attempts']), 1)

    def test_budget_before_effect(self):
        b = self.bundle()
        b['budget']['requests'] = 0
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with self.assertRaises(ValueError):
                execute(b, root)
            self.assertEqual(status(b, root)['attempts'], [])

    def test_missing_manifest_not_reinitialized(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            execute(b, root)
            db = sqlite3.connect(root / 'journal.sqlite3')
            db.execute('DELETE FROM manifest')
            db.commit()
            db.close()
            b['budget']['requests'] += 1
            with self.assertRaises(ValueError):
                execute(b, root)

    def test_orphan_intent_stops(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            (root / 'attempts' / 'orphan').mkdir(parents=True)
            with self.assertRaises(ValueError):
                execute(b, root)

    def test_mapping_and_scores_caps(self):
        for change in ('index', 'hash', 'token', 'variant'):
            b = self.bundle()
            a = b['arms'][0]
            if change == 'index':
                a['passages'][0]['document_index'] = 1
            if change == 'hash':
                a['documents_sha256'] = 'x'
            if change == 'token':
                a['pair_tokens'][0] = 8193
            if change == 'variant':
                a['variant'] = 'ATTRIBUTION'
            with self.assertRaises(ValueError):
                validate(b)

    def test_unknown_reservation_preserved(self):
        b = self.bundle()
        b['mock_plan'] = {'BASELINE': {'fault': 'timeout_after_send'}}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with self.assertRaises(TimeoutError):
                execute(b, root)
            s = status(b, root)
            self.assertEqual(s['outstanding_reservations']['pairs'], len(b['arms'][0]['documents']))
            self.assertEqual(s['unknown_usage_attempts'], 1)

    def test_config_drift_rejected(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            execute(b, root)
            b['budget']['attempts'] += 1
            with self.assertRaises(ValueError):
                status(b, root)

    def test_success_receipt_corruption_rejected(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            s = execute(b, root)
            p = root / 'attempts' / s['attempts'][0]['id'] / 'raw_receipt.json'
            p.write_text('{}')
            with self.assertRaises(ValueError):
                execute(b, root)

    def child(self, b, root, d):
        path = Path(d) / 'bundle.json'
        path.write_text(json.dumps(b), encoding='utf-8')
        return subprocess.run([sys.executable, '-B', '-m', 'pipeline_v2.experiments.cm4_controlled_rerank', 'execute', '--bundle', str(path), '--run-dir', str(root)], cwd=ROOT, capture_output=True, text=True)

    def test_process_crashes_conservative_and_receipt_recovery(self):
        for fault, code in [('crash_before_send', 91), ('crash_after_send', 92), ('crash_after_receipt', 93)]:
            b = self.bundle()
            b['mock_plan'] = {'BASELINE': {'fault': fault}}
            with tempfile.TemporaryDirectory() as d:
                root = Path(d) / 'run'
                result = self.child(b, root, d)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                with self.assertRaises(ValueError):
                    execute(b, root)
                if fault == 'crash_after_receipt':
                    self.assertEqual(collect(b, root)['inflight'], 0)
                    self.assertEqual(len(collect(b, root)['attempts']), 1)
                else:
                    self.assertEqual(status(b, root)['inflight'], 1)

    def test_actual_two_process_lock(self):
        b = self.bundle()
        b['mock_plan'] = {variant: {'delay_seconds': 0.2} for variant in ('BASELINE', 'PROPOSITION')}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'bundle.json'
            path.write_text(json.dumps(b))
            root = Path(d) / 'run'
            command = [sys.executable, '-B', '-m', 'pipeline_v2.experiments.cm4_controlled_rerank', 'execute', '--bundle', str(path), '--run-dir', str(root)]
            first = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            deadline = time.monotonic() + 5
            while not list((root / 'attempts').glob('*/intent.json')) and time.monotonic() < deadline:
                time.sleep(0.01)
            second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            out, err = first.communicate(timeout=10)
            self.assertEqual(first.returncode, 0, out + err)
            self.assertEqual(second.returncode, 2)
            self.assertEqual(len(status(b, root)['attempts']), len(b['arms']))

    def test_safe_retry_releases_only_unsent_budget(self):

        class Once(MockTransport):
            failed = False

            def submit(self, *args):
                if not self.failed:
                    self.failed = True
                    raise SafeFailure('Unsent')
                return super().submit(*args)
        b = self.bundle()
        client = Once({})
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with self.assertRaises(SafeFailure):
                execute(b, root, transport=client)
            s = status(b, root)
            self.assertEqual(s['reserved']['requests'], 0)
            self.assertEqual(s['reserved']['attempts'], 1)
            s = execute(b, root, transport=client, retry_safe=True)
            self.assertEqual(s['reserved']['requests'], len(b['arms']))
            self.assertEqual(s['reserved']['retries'], 1)

    def test_explicit_identical_cache_not_historical(self):
        b = self.bundle()
        b['reuse_identical'] = True
        for a in b['arms']:
            if a['variant'] == 'PROPOSITION':
                base = next((x for x in b['arms'] if x['variant'] == 'BASELINE' and x['search_query_id'] == a['search_query_id']))
                a['query'] = base['query']
                a['query_sha256'] = base['query_sha256']
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            s = execute(b, root)
            self.assertEqual(s['cache_hits'], len(b['arms']) // 2)
            self.assertEqual(len(s['attempts']), len(b['arms']) // 2)
            self.assertEqual(status(b, root), execute(b, root))

    def test_nan_missing_and_bool_scores_rejected(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.contracts import scores_valid
        for scores in ([float('nan')], [True], [], [float('inf')]):
            with self.assertRaises(ValueError):
                scores_valid(scores, 1)

    def test_unsupported_cap_before_any_send(self):
        b = self.bundle()
        b['mode'] = 'real'
        b['operator_authorized'] = True
        b['budget']['cost_usd'] = 1
        for a in b['arms']:
            a['token_status'] = 'VERIFIED'
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with self.assertRaises(ValueError):
                execute(b, root, allow_real=True)
            self.assertFalse(root.exists())

    def test_strict_boolean_flags_and_cohort_binding(self):
        for flag in ('context_enabled', 'reuse_identical', 'operator_authorized'):
            b = self.bundle()
            b[flag] = 'false'
            with self.assertRaises(ValueError):
                validate(b)
        b = self.bundle()
        b['arms'][1]['cohort'] = 'FOREIGN'
        with self.assertRaises(ValueError):
            validate(b)

    def test_receipt_token_types_are_exact(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.engine import receipt_valid
        b = self.bundle()
        a = b['arms'][0]
        logical = logical_id(a, b['scorer'])
        raw = dict(logical_id=logical, attempt_id='test', mode='mock', model=b['scorer']['model'], revision=b['scorer']['revision'], scores=[1.0] * len(a['documents']), pair_tokens=a['pair_tokens'], input_tokens=sum(a['pair_tokens']), output_tokens=0)
        receipt_valid(raw, a, logical, 'test', b)
        for field, value in [('pair_tokens', [float(n) for n in a['pair_tokens']]), ('input_tokens', float(sum(a['pair_tokens']))), ('output_tokens', False), ('padded_input_tokens', True)]:
            with self.assertRaises(ValueError):
                receipt_valid(dict(raw, **{field: value}), a, logical, 'test', b)

    def test_importer_original_need_binding_and_legacy_fixture(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.importer import load
        from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import run
        with tempfile.TemporaryDirectory() as d:
            fixture = Path(d) / 'import'
            command = [sys.executable, '-B', str(FIXTURE.parent / 'make_import_fixture.py'), '--output-dir', str(fixture)]
            child = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
            config = read(fixture / 'config.json')

            def imported(inputs, history):
                return load(history, inputs, inputs.with_suffix(inputs.suffix + '.sidecar.jsonl'), fixture / 'bindings.jsonl', fixture / 'data/task1_train_files_2026/cases', config)
            bundle = imported(fixture / 'inputs.jsonl', fixture / 'history.jsonl')
            self.assertEqual(len(bundle['arms']), 4)
            self.assertTrue(all((a['historical_mapping_status'] == 'UNKNOWN' and a['new_mapping_status'] == 'VERIFIED_PRE_SEND' for a in bundle['arms'])))
            original = [json.loads(line) for line in (fixture / 'history.jsonl').read_text().splitlines()]
            for index, mutation in enumerate(('query', 'retrieval', 'support')):
                rows = copy.deepcopy(original)
                builder = rows[0]['builder_input']
                if mutation == 'query':
                    builder['baseline_query'] = 'forged historical admission'
                    from pipeline_v2.experiments.cm4_controlled_rerank.contracts import text_hash
                    builder['baseline_query_sha256'] = text_hash(builder['baseline_query'])
                elif mutation == 'retrieval':
                    builder['retrieval_query'] = 'forged retrieval query'
                else:
                    support = dict(builder['proposition'], role='context', ref='forged-context')
                    builder['supports'].append(support)
                history = fixture / ('forged-' + str(index) + '.jsonl')
                history.write_text(''.join((json.dumps(row) + '\n' for row in rows)), encoding='utf-8')
                inputs = fixture / ('forged-inputs-' + str(index) + '.jsonl')
                run(history, inputs, fixture / ('forged-report-' + str(index) + '.json'))
                with self.assertRaises(ValueError):
                    imported(inputs, history)

    def test_evaluator_gold_paths_and_binding(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            execute(b, root)
            result = evaluate(b, root, FIXTURE / 'gold.json')
            summary = result['cohort_summary'][0]
            self.assertAlmostEqual(summary['baseline_recall_micro'], 1 / 3)
            self.assertAlmostEqual(summary['variant_recall_micro'], 2 / 3)
            self.assertFalse(summary['eligible_quality_gain'])
            self.assertTrue(any((row['lost'] for row in result['per_query_case'])))
            self.assertTrue(result['per_search_query'][0]['gold_paths'])
            self.assertTrue(result['gold_binding'])
            self.assertTrue(result['gold_source_sha256'])
            self.assertIn('baseline_conditional_pool_recall', summary)
            self.assertIn('mrr_gold_in_pool', summary)

    def test_censored_explicit_and_zero_gold_metrics(self):
        b = self.bundle()
        for arm in b['arms']:
            arm['cohort'] = '006926'
            arm['cohort_censored'] = True
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            execute(b, root)
            labels = {'mock_query_01.txt': [], 'mock_query_02.txt': ['absent-from-pool.txt']}
            result = evaluate(b, root, labels)
            summary = result['cohorts'][0]
            self.assertEqual(summary['status'], 'CENSORED')
            self.assertFalse(summary['eligible_quality_gain'])
            for key in ('baseline_recall_macro', 'variant_recall_macro',
                        'baseline_conditional_pool_recall', 'variant_conditional_pool_recall'):
                self.assertEqual(summary[key], 0.0)
            self.assertEqual(summary['mrr_gold_in_pool'], {'base': 0.0, 'variant': 0.0})

    def test_cap_boundary_and_missing_real_tokenizer(self):
        from unittest.mock import patch
        b = self.bundle()
        for arm in b['arms']:
            arm['pair_tokens'] = [8192] * len(arm['documents'])
        validate(b)
        b['mode'] = 'real'
        b['operator_authorized'] = True
        for arm in b['arms']:
            arm['token_status'] = 'VERIFIED'
            arm['new_mapping_status'] = 'VERIFIED_PRE_SEND'
            arm['original_preparation_binding'] = '1' * 64
            arm['admission_sha256'] = '2' * 64
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            with patch('pipeline_v2.reviews.cm4_quality_r2_7b.token_limits.load_local', return_value=None), patch('pipeline_v2.experiments.cm4_controlled_rerank.engine.RealTransport') as client:
                with self.assertRaisesRegex(ValueError, 'tokenizer'):
                    execute(b, root, allow_real=True)
                client.assert_not_called()
            self.assertFalse(root.exists())

    def test_reordered_documents_even_equal_text_refs_rejected(self):
        from pipeline_v2.agent_harness.contracts import fingerprint
        b = self.bundle()
        arm = b['arms'][0]
        # Equal text in slots1/2 cannot prove their distinct candidate case refs.
        self.assertEqual(arm['documents'][1], arm['documents'][2])
        arm['passages'][1], arm['passages'][2] = arm['passages'][2], arm['passages'][1]
        arm['preparation_binding'] = fingerprint(arm['preparation'])
        with self.assertRaises(ValueError):
            validate(b)

    def test_import_source_bound_original_query(self):
        from pipeline_v2.agent_harness.contracts import fingerprint
        from pipeline_v2.experiments.context_manager_v2.source_gate import query_text
        from pipeline_v2.experiments.cm4_controlled_rerank.contracts import text_hash
        from pipeline_v2.experiments.cm4_controlled_rerank.importer import load, builder_input
        from pipeline_v2.reviews.cm4_quality_r2_7b.adapter import export
        from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import run
        with tempfile.TemporaryDirectory() as d:
            fixture = Path(d) / 'import'
            child = subprocess.run([sys.executable, '-B', str(FIXTURE.parent / 'make_import_fixture.py'), '--output-dir', str(fixture)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
            bindings = [json.loads(line) for line in (fixture / 'bindings.jsonl').read_text().splitlines()]
            for binding in bindings:
                prepared = read(binding['prepared_path'])
                need = prepared['need']
                raw = (fixture / 'data/task1_train_files_2026/cases' / binding['query_case_id']).read_bytes()
                projected = builder_input(prepared, prepared['query'], raw)
                need['source_bound'] = True
                need['source_query_contract'] = 'cm4-source-bound-v5'
                query = query_text({'proposition': projected['proposition'], 'a_supports': projected['supports'], 'source_query_contract': need['source_query_contract']})
                prepared['query'] = query
                need['source_query_text'] = query
                need['source_query_sha256'] = text_hash(query)
                need['retrieval_query_provenance'] = {'retrieval_query_sha256': text_hash(need['retrieval_query'])}
                prepared.pop('binding')
                prepared['binding'] = fingerprint(prepared)
                Path(binding['prepared_path']).write_text(json.dumps(prepared), encoding='utf-8')
                binding['prepared_binding'] = prepared['binding']
                admission = read(binding['admission_path'])
                admission['payload']['query'] = query
                Path(binding['admission_path']).write_text(json.dumps(admission), encoding='utf-8')
                from hashlib import sha256
                binding['admission_sha256'] = sha256(Path(binding['admission_path']).read_bytes()).hexdigest()
            locators = fixture / 'sourcebound-bindings.jsonl'
            locators.write_text(''.join(json.dumps(row) + '\n' for row in bindings), encoding='utf-8')
            history = fixture / 'sourcebound-history.jsonl'
            self.assertEqual(export(locators, fixture, history)['ready'], 2)
            inputs = fixture / 'sourcebound-inputs.jsonl'
            run(history, inputs, fixture / 'sourcebound-report.json')
            result = load(history, inputs, inputs.with_suffix('.jsonl.sidecar.jsonl'), locators, fixture / 'data/task1_train_files_2026/cases', read(fixture / 'config.json'))
            self.assertEqual(len(result['arms']), 4)
            for arm in result['arms']:
                if arm['variant'] == 'BASELINE':
                    binding = next(row for row in bindings if row['search_query_id'] == arm['search_query_id'])
                    self.assertEqual(arm['query'], read(binding['admission_path'])['payload']['query'])


    def test_reused_source_drift_rejected_without_touching_production(self):
        from unittest.mock import patch
        from pipeline_v2.experiments.cm4_controlled_rerank import engine
        bundle = self.bundle()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'run'
            execute(bundle, root)
            hashes = engine.reused_source_hashes(ROOT)
            self.assertIn(
                'pipeline_v2/experiments/context_manager_v2/shortlist_policy.py',
                hashes,
            )
            for relative in engine.REUSED_SOURCE_PATHS:
                changed = dict(hashes, **{relative: '0' * 64})
                with self.subTest(relative=relative), patch.object(
                    engine, 'reused_source_hashes', return_value=changed
                ):
                    with self.assertRaisesRegex(ValueError, 'drift'):
                        status(bundle, root)


    def test_real_missing_lineage_blocks_before_tokenizer_or_client(self):
        from unittest.mock import patch
        b = self.bundle()
        b['mode'] = 'real'
        b['operator_authorized'] = True
        for arm in b['arms']:
            arm.update(
                token_status='VERIFIED',
                new_mapping_status='VERIFIED_PRE_SEND',
                original_preparation_binding='1' * 64,
                admission_sha256='2' * 64,
            )
        for field, value in [('new_mapping_status', 'UNKNOWN'),
                             ('original_preparation_binding', None),
                             ('admission_sha256', 'not-a-sha256')]:
            changed = copy.deepcopy(b)
            changed['arms'][-1][field] = value
            with self.subTest(field=field), tempfile.TemporaryDirectory() as d:
                root = Path(d) / 'run'
                with patch('pipeline_v2.reviews.cm4_quality_r2_7b.token_limits.load_local') as tokenizer, patch('pipeline_v2.experiments.cm4_controlled_rerank.engine.RealTransport') as client:
                    with self.assertRaisesRegex(ValueError, 'lineage'):
                        execute(changed, root, allow_real=True)
                    tokenizer.assert_not_called()
                    client.assert_not_called()
                self.assertFalse(root.exists())

if __name__ == '__main__':
    unittest.main()
