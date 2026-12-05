"""Offline checks for preserving the failed G1 prefix and its finite successor."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_qwen38_g1_recovery_20261205 import run_ag
from pipeline_v2.tests.test_controller_smoke import Owners, FakeProvider

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'pipeline_v2/reviews/cm4_qwen38_g1_recovery_20261205'


class G1SuccessorTests(unittest.TestCase):
    def setUp(self):
        self.proof = read_json(REVIEW / 'PREDECESSOR.json')
        self.plan = read_json(REVIEW / 'G1_PLAN.json')
        self.prior, self.journal = run_ag.verify_predecessor(self.proof)
        self.owners = Owners()
        prefix = smoke.FENCE_PREFIX + self.prior['run_id']
        admission = read_json(self.journal / 'admission.json')
        self.owners.values[prefix] = {
            **admission, 'max_generation_calls': 12, 'max_runtime_calls': 1,
            'configuration_sha256': fingerprint(self.prior['configuration']), 'allowance_reset': False}
        for row in self.proof['summary']['rows']:
            if row['admitted']:
                saved = read_json(self.journal / 'effects' / row['id'] / 'admission.json')
                self.owners.values[prefix + ':effect:' + row['id']] = smoke._effect_fence(self.prior, saved)

    def test_prefix_raw_receipts_and_postchecks_revalidate_without_writes(self):
        run_ag.verify_remote_predecessor(self.prior, self.journal, self.owners)
        self.assertEqual(self.owners.put_calls, [])
        self.assertEqual(self.proof['summary']['known_input_tokens'], 21960)
        self.assertEqual(self.proof['summary']['invalid_calls'], 1)

    def test_missing_or_modified_remote_grant_is_not_recreated(self):
        key = smoke.FENCE_PREFIX + self.prior['run_id']
        for changed in (None, {'allowance_reset': True}):
            self.owners.values[key] = changed
            with self.assertRaisesRegex(RuntimeError, 'remote grant'):
                run_ag.verify_remote_predecessor(self.prior, self.journal, self.owners)
        self.assertFalse(self.owners.put_calls)

    def test_missing_effect_fence_blocks(self):
        del self.owners.values[smoke.FENCE_PREFIX + self.prior['run_id'] + ':effect:identity-cites-other']
        with self.assertRaisesRegex(RuntimeError, 'effect fence'):
            run_ag.verify_remote_predecessor(self.prior, self.journal, self.owners)

    def test_unstarted_effect_remote_fence_blocks(self):
        self.owners.values[smoke.FENCE_PREFIX + self.prior['run_id'] + ':effect:direct-unresolved'] = {'unexpected': True}
        with self.assertRaisesRegex(RuntimeError, 'effect fence'):
            run_ag.verify_remote_predecessor(self.prior, self.journal, self.owners)

    def test_active_cpu_blocks(self):
        self.owners.values['global-cpu-owner'] = {'active': True}
        with self.assertRaisesRegex(RuntimeError, 'CPU owner'):
            run_ag.verify_remote_predecessor(self.prior, self.journal, self.owners)

    def test_changed_local_pin_blocks(self):
        proof = deepcopy(self.proof)
        proof['artifact_pins'][next(iter(proof['artifact_pins']))] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'artifact changed'):
            run_ag.verify_predecessor(proof)

    def test_new_predecessor_journal_file_blocks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in self.proof['artifact_pins']:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            extra = root / self.journal.relative_to(ROOT) / 'unexpected.json'
            extra.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'journal changed'):
                run_ag.verify_predecessor(self.proof, root)

    def test_exact_five_probe_scope_and_cost(self):
        ids = [p['id'] for p in self.plan['probes']]
        self.assertEqual(ids, ['identity-cites-B', 'identity-cites-other', 'identity-unresolved',
                               'direct-cites-other', 'direct-unresolved'])
        budget = read_json(REVIEW / 'COST_BUDGET.json')
        self.assertEqual((budget['max_generation_input_tokens'], budget['max_generation_output_tokens']), (18119, 5120))
        self.assertEqual(budget['cumulative_max_generation_calls'], 14)
        self.assertFalse(budget['E1_E2_authorized'])
        for probe in self.plan['probes']:
            old = next(p for p in self.prior['probes'] if p['id'] == probe['id'])
            self.assertEqual(probe['rendered_prompt'], old['rendered_prompt'])
            self.assertEqual(probe['expected_input_tokens'], old['expected_input_tokens'])

    def test_five_probe_fake_provider_resume_does_not_resend(self):
        provider = FakeProvider(self.plan)
        def wait(call, telemetry):
            if call.kind == 'inspect_runtime':
                return provider.wait(call, telemetry)
            prompt, schema, cap = call.args
            probe = next(p for p in self.plan['probes'] if p['rendered_prompt'] == prompt and p['schema'] == schema)
            fields = schema['anyOf'][0]['properties']['args']['anyOf'][0]['properties']
            args = {'citation_relation': fields['citation_relation']['enum'][0],
                    'reason': 'Protocol fixture.', 'b_refs': []}
            for key in ('a_refs', 'identity_refs'):
                args[key] = fields[key]['items'].get('enum', [])[:fields[key]['minItems']]
            raw = deepcopy(read_json(self.journal / 'effects/identity-cites-B/raw.json'))
            raw.update(text=json.dumps({'action': 'conclude_candidate', 'args': args}),
                       input_tokens=probe['expected_input_tokens'], output_tokens=100)
            return raw
        with tempfile.TemporaryDirectory() as temp:
            kwargs = dict(owners=self.owners, method_factory=provider.factory, resolve=provider.resolve, wait=wait)
            result = smoke.run(self.plan, Path(temp) / 'new', **kwargs)
            self.assertEqual(result['generation_success'], 5)
            smoke.run(self.plan, Path(temp) / 'new', **kwargs)
            self.assertEqual(len(provider.methods['generate'].calls), 5)
            self.assertEqual(len(provider.methods['inspect_runtime'].calls), 1)
        run_ag.verify_predecessor(self.proof)

    def wrapper_fixture(self, root):
        review = root / 'review'
        review.mkdir()
        ready = {'status': 'LOCAL_READY_FOR_AG_G1_SUCCESSOR', 'artifact_pins': {}}
        for name, value in [('READY.json', ready), ('PREDECESSOR.json', self.proof),
                            ('G1_PLAN.json', self.plan),
                            ('COST_BUDGET.json', read_json(REVIEW / 'COST_BUDGET.json'))]:
            (review / name).write_text(json.dumps(value), encoding='utf-8')
        return review

    def test_wrapper_rechecks_after_grant_and_accumulates_acceptance_idempotently(self):
        result = {'status': 'PASS_G1_PROTOCOL', 'known_input_tokens': 18119,
                  'known_output_tokens': 500, 'known_provider_seconds': 5.0}
        events = []
        def local_check(_proof):
            events.append('local')
            return self.prior, self.journal
        def remote_check(*_args):
            events.append('remote')
        def fake_run(plan, directory, **kwargs):
            events.append('grant')
            kwargs['method_factory'](plan)
            events.append('spawn')
            directory.mkdir(parents=True, exist_ok=True)
            return deepcopy(result)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            review = self.wrapper_fixture(root)
            with patch.object(run_ag, 'ROOT', root), patch.object(run_ag, 'OUT', review), \
                 patch.object(run_ag, 'verify_predecessor', side_effect=local_check), \
                 patch.object(run_ag, 'verify_remote_predecessor', side_effect=remote_check), \
                 patch.object(run_ag, 'load_configuration') as cfg, \
                 patch.object(smoke, 'validate_plan'), patch.object(smoke, '_default_owners', return_value=self.owners), \
                 patch.object(smoke, '_default_methods', return_value={}), patch.object(smoke, 'run', side_effect=fake_run), \
                 redirect_stdout(io.StringIO()):
                cfg.return_value.snapshot.side_effect = lambda: deepcopy(self.plan['configuration'])
                cfg.return_value.environment.return_value = {'MODAL_PROFILE': 'ducvan122006', 'MODAL_ENVIRONMENT': 'main'}
                run_ag.main([])
                self.assertEqual(events, ['local', 'remote', 'grant', 'local', 'remote', 'spawn', 'local', 'remote'])
                accepted_path = root / 'cache/cm4-g1-executions' / self.plan['run_id'] / 'G1_ACCEPTED.json'
                accepted = read_json(accepted_path)
                self.assertEqual(accepted['cumulative_known_cost_floor']['known_input_tokens'], 40079)
                self.assertEqual(accepted['cumulative_known_cost_floor']['known_output_tokens'], 1147)
                self.assertEqual(accepted['historical_invalid_calls'], 1)
                self.assertFalse(accepted['E1_E2_authorized'])
                run_ag.main([])
                self.assertEqual(read_json(accepted_path), accepted)

    def test_wrapper_changed_prefix_after_grant_blocks_before_spawn(self):
        events = []
        def fake_run(plan, directory, **kwargs):
            kwargs['method_factory'](plan)
            events.append('spawn')
            self.fail('Changed prefix must prevent provider methods from being obtained')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            review = self.wrapper_fixture(root)
            with patch.object(run_ag, 'ROOT', root), patch.object(run_ag, 'OUT', review), \
                 patch.object(run_ag, 'verify_predecessor', side_effect=[(self.prior, self.journal), RuntimeError('prefix changed')]), \
                 patch.object(run_ag, 'verify_remote_predecessor'), patch.object(run_ag, 'load_configuration') as cfg, \
                 patch.object(smoke, 'validate_plan'), patch.object(smoke, '_default_owners', return_value=self.owners), \
                 patch.object(smoke, '_default_methods') as methods, patch.object(smoke, 'run', side_effect=fake_run), \
                 redirect_stdout(io.StringIO()):
                cfg.return_value.snapshot.side_effect = lambda: deepcopy(self.plan['configuration'])
                cfg.return_value.environment.return_value = {'MODAL_PROFILE': 'ducvan122006', 'MODAL_ENVIRONMENT': 'main'}
                with self.assertRaisesRegex(RuntimeError, 'prefix changed'):
                    run_ag.main([])
                methods.assert_not_called()
                self.assertEqual(events, [])


if __name__ == '__main__':
    unittest.main()
