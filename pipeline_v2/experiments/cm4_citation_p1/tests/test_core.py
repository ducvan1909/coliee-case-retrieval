"""Offline evidence ablation tests; no production corpus or provider writes."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_citation_probe import core as probe
from pipeline_v2.experiments.cm4_citation_probe.prompts import CITATION_V2
from pipeline_v2.experiments.cm4_citation_probe.tests import test_probe as fixtures
from pipeline_v2.experiments.cm4_citation_probe.tests.test_probe import (
    ASSETS, DIAG, ROOT, ScriptedTransport)
from pipeline_v2.experiments.cm4_citation_p1 import core


@unittest.skipUnless((ASSETS/'tokenizer.json').exists() and (DIAG/'index.json').exists(),
                     'Pinned local source/tokenizer unavailable')
class P1Tests(unittest.TestCase):
    def reference(self, directory):
        original, _ = fixtures.ProbeTests().prepared(directory)
        probe.run(original, transport=ScriptedTransport())
        reference = Path(directory) / 'v2'
        probe.prepare(ROOT, reference, diagnostic=Path(directory)/'diagnostic', expected_count=2,
                      citation_prompt='citation_v2', reference_run=original)
        probe.run(reference, transport=ScriptedTransport())
        return reference

    def prepared(self, directory):
        reference = self.reference(directory)
        run = Path(directory) / 'p1'
        plan = core.prepare(ROOT, run, reference_run=reference, expected_count=2)
        return run, reference, plan

    def test_exact_old_rows_and_non_evidence_fields_preserved_new_bytes_verified(self):
        with TemporaryDirectory() as directory:
            run, reference, plan = self.prepared(directory)
            old = {j['job_id']: j for j in probe.read(reference/'plan.json')['jobs']}
            self.assertEqual(plan['initial_submissions'], 2)
            self.assertFalse(plan['context_unfit'])
            self.assertEqual(plan['citation_prompt_version'], 'citation_v2')
            for job in plan['jobs']:
                previous = old[job['reference_job_id']]
                left = probe.read(reference/'requests'/previous['job_id']/'payload.json')
                folder = run/'requests'/job['job_id']
                right = probe.read(folder/'payload.json')
                self.assertEqual(right['excerpts'][:len(left['excerpts'])], left['excerpts'])
                roles = right['m6']['identity_check']['roles']
                for key, refs in left['m6']['identity_check']['roles'].items():
                    self.assertEqual(roles[key][:len(refs)], refs)
                spec = probe.read(folder/'spec.json')
                self.assertEqual(spec['instructions'], CITATION_V2)
                self.assertEqual(job['output_cap'], previous['output_cap'])
                self.assertLessEqual(job['input_tokens'], 8500)
                for row in right['excerpts']:
                    raw = (ROOT/'data/task1_train_files_2026/cases'/row['case_id']).read_bytes()
                    self.assertEqual(raw[slice(*row['span_bytes'])].decode('utf-8'), row['text'])
                restored = deepcopy(right)
                for key in ('excerpts', 'current_payload_source_refs'):
                    restored[key] = left[key]
                for key in ('a_refs', 'identity_refs', 'b_refs'):
                    restored['available_tools'][0]['parameters']['properties'][key] = (
                        left['available_tools'][0]['parameters']['properties'][key])
                restored['m6']['identity_check']['roles'] = left['m6']['identity_check']['roles']
                self.assertEqual(restored, left)
            self.assertFalse(list(run.glob('requests/*/admission.json')))

    def test_resume_success_does_not_resend_or_create_canonical_edges(self):
        with TemporaryDirectory() as directory:
            run, _, _ = self.prepared(directory)
            transport = ScriptedTransport()
            self.assertEqual(core.run(run, limit=1, transport=transport)['finished_attempts'], 1)
            self.assertTrue(core.run(run, transport=transport)['all_success'])
            self.assertTrue(core.run(run, transport=transport)['all_success'])
            self.assertEqual(transport.calls, 2)
            self.assertEqual(core.summarize(run)['canonical_edges_written'], 0)
            self.assertEqual(core.summarize(run)['native_bound_scope_readiness'], 'not_assessed')

    def test_unknown_and_invalid_are_durable_and_never_resent(self):
        for mode in ('unknown', 'invalid'):
            with self.subTest(mode=mode), TemporaryDirectory() as directory:
                run, _, _ = self.prepared(directory)
                transport = ScriptedTransport(mode)
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
                self.assertEqual(transport.calls, 1)
                summary = core.summarize(run)
                self.assertEqual(summary['status_counts'][mode], 1)
                self.assertFalse(summary['all_success'])

    def test_raw_source_reference_and_evidence_tamper_block_before_admission(self):
        with TemporaryDirectory() as directory:
            run, _, plan = self.prepared(directory)
            original_reader = Path.read_bytes
            raw_target = Path(next(iter(plan['raw_sources'])))

            def corrupt_raw(path):
                raw = original_reader(path)
                return raw + b'changed' if path.resolve() == raw_target.resolve() else raw

            transport = ScriptedTransport()
            with patch.object(Path, 'read_bytes', corrupt_raw):
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
            for path in (Path(next(k for k in plan['reference_files'] if k.endswith('result.json'))),
                         run/'requests'/plan['jobs'][0]['job_id']/'evidence.json'):
                before = original_reader(path)
                try:
                    path.write_bytes(b'{}')
                    with self.assertRaises(HarnessError):
                        core.run(run, transport=transport)
                finally:
                    path.write_bytes(before)
            self.assertEqual(transport.calls, 0)
            self.assertFalse(list(run.glob('requests/*/admission.json')))

    def test_context_unfit_is_cohort_wide_and_has_no_submission(self):
        with TemporaryDirectory() as directory:
            reference = self.reference(directory)
            run = Path(directory)/'p1'
            original_count = ModalQwenTransport._count_prompt

            def unfit_supplemental_only(transport, prompt):
                # The original comparator must still pass exact-token verification.
                return 8501 if '"p1-' in prompt else original_count(transport, prompt)

            with patch.object(ModalQwenTransport, '_count_prompt', unfit_supplemental_only):
                plan = core.prepare(ROOT, run, reference_run=reference, expected_count=2)
            self.assertEqual(len(plan['context_unfit']), 2)
            self.assertEqual(plan['initial_submissions'], 2)
            with patch.object(core, 'ModalQwenTransport', side_effect=AssertionError('must not construct/send')):
                with self.assertRaises(HarnessError):
                    core.run(run)
            self.assertFalse(list(run.glob('requests/*/admission.json')))

    def test_default_transport_uses_real_adapter_with_mocked_class_method(self):
        with TemporaryDirectory() as directory:
            run, _, plan = self.prepared(directory)
            job = plan['jobs'][0]
            payload = probe.read(run/'requests'/job['job_id']/'payload.json')
            a_ref = payload['m6']['identity_check']['roles']['a_refs'][0]
            action = {'action':'conclude_candidate', 'args': {'citation_relation':'unresolved',
                'a_refs':[a_ref], 'identity_refs':[], 'b_refs':[],
                'reason':'Local SDK-boundary protocol fixture, not a semantic conclusion.'}}
            call = Mock(object_id='fc-local-p1')
            call.get.return_value = {'text':json.dumps(action), 'input_tokens':job['input_tokens'],
                'output_tokens':80, 'latency_seconds':0.01, 'finish_reason':'stop',
                'model':core.MODEL, 'revision':core.MODEL_REVISION,
                'vllm_version':core.VLLM_VERSION, 'gpu':'NVIDIA L40S'}
            with patch('modal.Cls.from_name') as lookup:
                remote = lookup.return_value.return_value
                remote.generate.hydrate.return_value.object_id = plan['controller_function_id']
                remote.generate.spawn.return_value = call
                result = core.run(run, limit=1)
                lookup.assert_called_once_with(probe.APP_NAME, 'Qwen')
                remote.generate.spawn.assert_called_once()
            self.assertEqual(result['status_counts']['success'], 1)
            self.assertEqual(result['reported_input_tokens'], job['input_tokens'])

    def test_reference_must_be_complete_and_same_controller(self):
        with TemporaryDirectory() as directory:
            reference = self.reference(directory)
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, Path(directory)/'p1', reference_run=reference, expected_count=2,
                             controller_function_id='fu-Different')
            with patch.object(core, 'CITATION_V2', 'A changed prompt is not an evidence-only comparison.'):
                with self.assertRaises(HarnessError):
                    core.prepare(ROOT, Path(directory)/'p1', reference_run=reference, expected_count=2)
            self.assertFalse((Path(directory)/'p1').exists())
            plan = probe.read(reference/'plan.json')
            folder = reference/'requests'/plan['jobs'][-1]['job_id']
            # Remove a test-owned receipt only; the actual reference corpus is never mutated.
            (folder/'result.json').unlink()
            (folder/'result.sha256.json').unlink()
            with self.assertRaises(HarnessError):
                core.prepare(ROOT, Path(directory)/'p1', reference_run=reference, expected_count=2)
            self.assertFalse((Path(directory)/'p1').exists())

    def test_unresolved_admission_and_code_drift_never_submit_or_change_locked_state(self):
        with TemporaryDirectory() as directory:
            run, _, plan = self.prepared(directory)
            transport = ScriptedTransport()
            before = {str(p.relative_to(run)):probe.digest(p.read_bytes()) for p in run.rglob('*') if p.is_file()}
            with patch.object(core, 'source_binding', return_value={'different':'binding'}):
                self.assertFalse(core.summarize(run, allow_code_drift=True)['code_binding_matches'])
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
            self.assertEqual(before, {str(p.relative_to(run)):probe.digest(p.read_bytes())
                                      for p in run.rglob('*') if p.is_file()})
            job = plan['jobs'][0]
            core.write_once(run/'requests'/job['job_id']/'admission.json', core._admission(job))
            with self.assertRaises(HarnessError):
                core.run(run, transport=transport)
            self.assertEqual(transport.calls, 0)
            self.assertEqual(core.summarize(run)['unresolved_admissions'], [job['job_id']])

    def test_reference_is_rechecked_between_calls_before_next_admission(self):
        with TemporaryDirectory() as directory:
            run, _, plan = self.prepared(directory)
            target = Path(next(k for k in plan['reference_files'] if k.endswith('result.json')))
            before = target.read_bytes()

            class ChangeAfterFirstReply(ScriptedTransport):
                def send_frozen(self, *args):
                    reply = super().send_frozen(*args)
                    target.write_bytes(b'{}')
                    return reply

            transport = ChangeAfterFirstReply()
            try:
                with self.assertRaises(HarnessError):
                    core.run(run, transport=transport)
            finally:
                target.write_bytes(before)
            self.assertEqual(transport.calls, 1)
            self.assertEqual(len(list(run.glob('requests/*/admission.json'))), 1)
            self.assertEqual(core.summarize(run)['status_counts']['success'], 1)


if __name__ == '__main__':
    unittest.main()
