from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from pipeline_v2.agent_harness.contracts import HarnessError, ModelReply, TransportError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_citation_probe import core

ROOT = Path(__file__).resolve().parents[4]
DIAG = ROOT / core.DEFAULT_DIAGNOSTIC
ASSETS = ROOT / 'cache/tokenizers/qwen36_27b_fp8'


class ScriptedTransport(ModalQwenTransport):
    def __init__(self, mode='valid'):
        super().__init__(ASSETS, remote_factory=lambda: (_ for _ in ()).throw(AssertionError('provider forbidden')),
                         wait_seconds=None)
        self.calls = 0
        self.mode = mode

    def send_frozen(self, payload, request_id, schema, spec):
        self.verify_frozen_request(payload, schema, spec)
        self.calls += 1
        self.receipts.append({'call_id': 'scripted-' + str(self.calls), 'request_id': request_id,
                              'submission_attempted': True, 'finish_reason': 'stop', 'status': 'received',
                              'model': core.MODEL, 'revision': core.MODEL_REVISION,
                              'vllm_version': core.VLLM_VERSION, 'gpu': 'NVIDIA L40S',
                              'input_tokens': spec['input_tokens'], 'expected_input_tokens': spec['input_tokens'],
                              'output_tokens': 80, 'latency_ms': 0.1})
        if self.mode == 'unknown':
            raise TransportError('scripted unknown', unknown=True, input_tokens=123)
        fields = schema['anyOf'][0]['properties']['args']['properties']
        args = {}
        for key, field in fields.items():
            if field['type'] == 'array':
                args[key] = field['items'].get('enum', [])[:1]
            elif 'enum' in field:
                args[key] = 'unresolved' if key == 'citation_relation' else 'insufficient_evidence'
            else:
                args[key] = 'Local scripted protocol check; not a semantic label.'
        action = {'action': 'conclude_candidate', 'args': args}
        if self.mode == 'invalid':
            action['args']['invented'] = 'not allowed'
        return ModelReply(action=json.dumps(action), input_tokens=spec['input_tokens'],
                          output_tokens=80, latency_ms=0.1)


@unittest.skipUnless((ASSETS/'tokenizer.json').exists() and (DIAG/'index.json').exists(),
                     'Pinned local tokenizer/diagnostic not available')
class ProbeTests(unittest.TestCase):
    def prepared(self, directory, *, controller_function_id=core.MODAL_FUNCTION_ID):
        source = Path(directory)/'diagnostic'
        source.mkdir()
        rows = [row for row in core.read(DIAG/'index.json') if row['decision_request_id']][:2]
        (source/'index.json').write_text(json.dumps(rows), encoding='utf8')
        for row in rows:
            target = source/'requests'/row['decision_request_id']
            target.mkdir(parents=True)
            for name in ('payload.json', 'admission.json', 'manifest.json'):
                (target/name).write_bytes((DIAG/'requests'/row['decision_request_id']/name).read_bytes())
        run = Path(directory)/'probe'
        plan = core.prepare(ROOT, run, diagnostic=source, expected_count=2,
                            controller_function_id=controller_function_id)
        return run, plan

    def test_default_transport_loads_class_checks_plan_pin_and_sends_both_arms(self):
        with TemporaryDirectory() as directory:
            # A different frozen ID catches loaders accidentally using the global pin.
            run, plan = self.prepared(directory, controller_function_id='fu-PlanPinnedMethod')
            calls = []

            def spawn(prompt, schema, max_tokens):
                job = plan['jobs'][len(calls)]
                fields = schema['anyOf'][0]['properties']['args']['properties']
                args = {}
                for key, field in fields.items():
                    if field['type'] == 'array':
                        args[key] = field['items'].get('enum', [])[:1]
                    elif 'enum' in field:
                        args[key] = 'unresolved' if key == 'citation_relation' else 'insufficient_evidence'
                    else:
                        args[key] = 'Local default transport test; not a semantic conclusion.'
                call = Mock(object_id='fc-local-' + str(len(calls)))
                call.get.return_value = {
                    'text': json.dumps({'action': 'conclude_candidate', 'args': args}),
                    'input_tokens': job['input_tokens'], 'output_tokens': 80,
                    'latency_seconds': 0.01, 'finish_reason': 'stop', 'gpu': 'L40S',
                    'model': core.MODEL, 'revision': core.MODEL_REVISION, 'vllm_version': core.VLLM_VERSION}
                self.assertTrue(prompt)
                self.assertEqual(max_tokens, job['output_cap'])
                calls.append(call)
                return call

            with patch('modal.Cls.from_name') as lookup:
                remote = lookup.return_value.return_value
                remote.generate.hydrate.return_value.object_id = plan['controller_function_id']
                remote.generate.spawn.side_effect = spawn
                result = core.run(run, limit=2)  # Real ModalQwenTransport, no injected transport.
                lookup.assert_called_once_with(core.APP_NAME, 'Qwen')
                remote.generate.hydrate.assert_called_once_with()
                self.assertEqual(remote.generate.spawn.call_count, 2)
            self.assertEqual(result['status_counts']['success'], 2)
            self.assertEqual({r['arm'] for r in result['results']}, set(core.ARMS))
            self.assertEqual(result['reported_input_tokens'], sum(j['input_tokens'] for j in plan['jobs'][:2]))
            for row in result['results']:
                self.assertTrue(row['receipt']['submission_attempted'])
                self.assertEqual(row['receipt']['finish_reason'], 'stop')
            for call in calls:
                call.get.assert_called_once()

    def test_default_transport_wrong_method_pin_fails_before_spawn_and_is_not_retried(self):
        with TemporaryDirectory() as directory:
            run, _ = self.prepared(directory)
            with patch('modal.Cls.from_name') as lookup:
                remote = lookup.return_value.return_value
                remote.generate.hydrate.return_value.object_id = 'fu-WrongMethod'
                with self.assertRaises(HarnessError):
                    core.run(run, limit=1)
                with self.assertRaises(HarnessError):
                    core.run(run, limit=1)
                lookup.assert_called_once_with(core.APP_NAME, 'Qwen')
                remote.generate.spawn.assert_not_called()
            result = core.summarize(run)
            self.assertEqual(result['status_counts']['failure'], 1)
            self.assertFalse(result['results'][0]['receipt']['submission_attempted'])

    def test_default_transport_lookup_failure_records_no_submission_and_no_retry(self):
        with TemporaryDirectory() as directory:
            run, _ = self.prepared(directory)
            with patch('modal.Cls.from_name', side_effect=AttributeError('local lookup failure')) as lookup:
                with self.assertRaises(HarnessError):
                    core.run(run, limit=1)
                with self.assertRaises(HarnessError):
                    core.run(run, limit=1)
                self.assertEqual(lookup.call_count, 1)
            result = core.summarize(run)
            self.assertEqual(result['status_counts']['failure'], 1)
            self.assertFalse(result['results'][0]['receipt']['submission_attempted'])

    def test_exact_evidence_pairing_and_current_tokenizer_preflight(self):
        with TemporaryDirectory() as directory:
            run, plan = self.prepared(directory)
            self.assertEqual(plan['initial_submissions'], 4)
            self.assertEqual(plan['new_provider_calls'], 0)
            by_case = {}
            for job in plan['jobs']:
                body = core.read(run/'requests'/job['job_id']/'payload.json')
                by_case.setdefault(job['case_id'], {})[job['arm']] = body
            for arms in by_case.values():
                self.assertEqual(arms['legacy_frozen']['excerpts'], arms['citation_v1']['excerpts'])
                self.assertNotIn('identity_relation', arms['citation_v1']['available_tools'][0]['parameters']['properties'])
                self.assertNotIn('bridge', arms['citation_v1']['available_tools'][0]['parameters']['properties'])
            self.assertEqual(len(core.load_prepared(run)['jobs']), 4)

    def test_limit_resume_has_no_duplicate_success_and_no_canonical_edges(self):
        with TemporaryDirectory() as directory:
            run, _ = self.prepared(directory)
            transport = ScriptedTransport()
            self.assertEqual(core.run(run, limit=1, transport=transport)['finished_attempts'], 1)
            self.assertEqual(core.run(run, transport=transport)['finished_attempts'], 4)
            self.assertEqual(transport.calls, 4)
            self.assertTrue(core.run(run, transport=transport)['all_success'])
            self.assertEqual(transport.calls, 4)
            self.assertEqual(core.summarize(run)['canonical_edges_written'], 0)

    def test_unknown_is_durable_and_is_not_resent(self):
        with TemporaryDirectory() as directory:
            run, _ = self.prepared(directory)
            transport = ScriptedTransport('unknown')
            with self.assertRaises(HarnessError):
                core.run(run, transport=transport)
            with self.assertRaises(HarnessError):
                core.run(run, transport=transport)
            self.assertEqual(transport.calls, 1)
            result = core.summarize(run)
            self.assertEqual(result['status_counts']['unknown'], 1)
            self.assertEqual(result['reported_input_tokens'], 123)
            self.assertEqual(result['unknown_output_token_attempts'], 1)

    def test_invalid_output_records_usage_but_does_not_accept_or_retry(self):
        with TemporaryDirectory() as directory:
            run, _ = self.prepared(directory)
            transport = ScriptedTransport('invalid')
            with self.assertRaises(HarnessError):
                core.run(run, transport=transport)
            with self.assertRaises(HarnessError):
                core.run(run, transport=transport)
            self.assertEqual(transport.calls, 1)
            result = core.summarize(run)
            self.assertEqual(result['status_counts']['invalid'], 1)
            self.assertEqual(result['reported_output_tokens'], 80)

    def test_plan_request_and_result_tamper_abort_before_more_calls(self):
        for target in ('payload', 'result'):
            with self.subTest(target=target), TemporaryDirectory() as directory:
                run, plan = self.prepared(directory)
                transport = ScriptedTransport()
                if target == 'result':
                    core.run(run, limit=1, transport=transport)
                    path = run/'requests'/plan['jobs'][0]['job_id']/'result.json'
                else:
                    path = run/'requests'/plan['jobs'][0]['job_id']/'payload.json'
                path.write_bytes(b'{}')
                before = transport.calls
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
                self.assertEqual(transport.calls, before)

    def test_admission_without_result_never_resubmits(self):
        with TemporaryDirectory() as directory:
            run, plan = self.prepared(directory)
            job = plan['jobs'][0]
            core.write_once(run/'requests'/job['job_id']/'admission.json', {'status': 'uncertain'})
            transport = ScriptedTransport()
            with self.assertRaisesRegex(HarnessError, 'uncertain'):
                core.run(run, transport=transport)
            self.assertEqual(transport.calls, 0)

    def v2(self, directory, *, finish_reference=True):
        reference, plan = self.prepared(directory)
        if finish_reference:
            core.run(reference, transport=ScriptedTransport())
        destination = Path(directory) / 'v2'
        options = {'diagnostic': Path(directory) / 'diagnostic', 'expected_count': 2,
                   'citation_prompt': 'citation_v2', 'reference_run': reference}
        return reference, plan, destination, options

    def test_v2_reuses_completed_comparators_and_keeps_exact_evidence_and_schema(self):
        with TemporaryDirectory() as directory:
            reference, old, destination, options = self.v2(directory)
            before = {str(p.relative_to(reference)): core.digest(p.read_bytes())
                      for p in reference.rglob('*') if p.is_file()}
            plan = core.prepare(ROOT, destination, **options)
            self.assertEqual(plan['initial_submissions'], 2)
            self.assertEqual(plan['reference_summary']['finished_attempts'], 4)
            self.assertEqual(plan['decision_contract'], 'citation_v1')
            self.assertEqual(plan['citation_prompt_version'], 'citation_v2')
            self.assertEqual({j['arm'] for j in plan['jobs']}, {'citation_v2'})
            self.assertEqual(plan['input_files'], old['input_files'])
            old_jobs = {j['case_id']: j for j in old['jobs'] if j['arm'] == 'citation_v1'}
            for job in plan['jobs']:
                previous = old_jobs[job['case_id']]
                left = core.read(reference / 'requests' / previous['job_id'] / 'payload.json')
                right = core.read(destination / 'requests' / job['job_id'] / 'payload.json')
                self.assertEqual(job['schema_sha256'], previous['schema_sha256'])
                self.assertEqual(job['output_cap'], previous['output_cap'])
                for key in ('excerpts', 'current_payload_source_refs'):
                    self.assertEqual(left.get(key), right.get(key))
                self.assertEqual(left['m6']['identity_check']['roles'], right['m6']['identity_check']['roles'])
                right['m6']['identity_check'].pop('citation_prompt_version')
                right['available_tools'][0]['description'] = left['available_tools'][0]['description']
                if 'last_action_feedback' in left:
                    right['last_action_feedback']['guidance'] = left['last_action_feedback']['guidance']
                self.assertEqual(right, left)
            self.assertEqual(before, {str(p.relative_to(reference)): core.digest(p.read_bytes())
                                     for p in reference.rglob('*') if p.is_file()})
            self.assertFalse(list(destination.glob('requests/*/admission.json')))
            transport = ScriptedTransport()
            result = core.run(destination, transport=transport)
            self.assertTrue(result['all_success'])
            self.assertEqual(transport.calls, 2)
            self.assertEqual(result['canonical_edges_written'], 0)

    def test_archived_inspect_allows_code_drift_but_run_and_tampered_result_do_not(self):
        with TemporaryDirectory() as directory:
            reference, plan, _, _ = self.v2(directory)
            transport = ScriptedTransport()
            frozen = {str(p.relative_to(reference)): core.digest(p.read_bytes())
                      for p in reference.rglob('*') if p.is_file()}
            with patch.object(core, 'source_binding', return_value={'changed': 'binding'}):
                self.assertTrue(core.summarize(reference, allow_code_drift=True)['all_success'])
                with self.assertRaises(HarnessError):
                    core.run(reference, transport=transport)
                self.assertEqual(transport.calls, 0)
                self.assertEqual(frozen, {str(p.relative_to(reference)): core.digest(p.read_bytes())
                                         for p in reference.rglob('*') if p.is_file()})
                path = reference / 'requests' / plan['jobs'][0]['job_id'] / 'result.json'
                path.write_bytes(b'{}')
                with self.assertRaises(HarnessError):
                    core.summarize(reference, allow_code_drift=True)

    def test_v2_rejects_incomplete_reference_and_missing_reference(self):
        with TemporaryDirectory() as directory:
            _, _, destination, options = self.v2(directory, finish_reference=False)
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, destination, **options)
            self.assertFalse(destination.exists())
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, destination, citation_prompt='citation_v2', expected_count=2)

    def test_v2_reference_mutation_blocks_before_next_submission(self):
        with TemporaryDirectory() as directory:
            reference, old, destination, options = self.v2(directory)
            core.prepare(ROOT, destination, **options)
            result = reference / 'requests' / old['jobs'][0]['job_id'] / 'result.json'
            result.write_bytes(b'{}')
            transport = ScriptedTransport()
            with self.assertRaises(HarnessError):
                core.run(destination, transport=transport)
            self.assertEqual(transport.calls, 0)
            self.assertFalse(list(destination.glob('requests/*/admission.json')))

    def test_v2_rejects_different_controller_and_resealed_runtime_pin(self):
        with TemporaryDirectory() as directory:
            reference, old, destination, options = self.v2(directory)
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, destination, controller_function_id='fu-Different', **options)
            first = reference / 'requests' / old['jobs'][0]['job_id']
            result = core.read(first / 'result.json')
            result['receipt']['revision'] = 'wrong-model-revision'
            (first / 'result.json').write_text(json.dumps(result), encoding='utf-8')
            (first / 'result.sha256.json').write_text(json.dumps({
                'sha256': core.digest((first / 'result.json').read_bytes())}), encoding='utf-8')
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, destination, **options)
            self.assertFalse(destination.exists())

    def test_comparator_usage_must_match_real_transport_not_equal_valued_invalid_types(self):
        with TemporaryDirectory() as directory:
            reference, plan = self.prepared(directory)
            core.run(reference, limit=1, transport=ScriptedTransport())
            job = plan['jobs'][0]
            original = core.read(reference / 'requests' / job['job_id'] / 'result.json')
            core._verify_completed_receipt(original, job, plan['controller_pin'])
            for change in ('zero_output', 'float_input', 'float_expected', 'invalid_gpu', 'latency_mismatch'):
                with self.subTest(change=change):
                    result = deepcopy(original)
                    if change == 'zero_output':
                        result['output_tokens'] = result['receipt']['output_tokens'] = 0
                    elif change == 'float_input':
                        result['receipt']['input_tokens'] = float(result['input_tokens'])
                    elif change == 'float_expected':
                        result['receipt']['expected_input_tokens'] = float(result['input_tokens'])
                    elif change == 'invalid_gpu':
                        result['receipt']['gpu'] = 'different-gpu'
                    else:
                        result['receipt']['latency_ms'] = result['provider_latency_ms'] + 1
                    with self.assertRaises(HarnessError):
                        core._verify_completed_receipt(result, job, plan['controller_pin'])


if __name__ == '__main__':
    unittest.main()
