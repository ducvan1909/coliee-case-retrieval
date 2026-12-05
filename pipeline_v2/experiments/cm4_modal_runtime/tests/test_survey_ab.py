"""Historical-only A/B reconstruction; active fresh service rejects these presets."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import socket
from unittest import TestCase, main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import historical_fresh_case as fresh, survey_ab as ab, survey_audit, worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, write_once
from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
from pipeline_v2.experiments.context_manager_v2 import live
from .test_resume_service import MemoryOwners
from .test_fresh_case_worker import ROOT, current_manifest
from .test_recovery_worker import frozen_local_plan


def archived_spec(root,mp,work,*,authorized=False,survey_arm=None):
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
    return fresh._build(root,read_json(mp),digest(mp),work,authorized,survey_arm)


class SurveyABTests(TestCase):
    def test_only_two_exact_arms_with_unchanged_limits_are_authorized(self):
        cfg = ab.launch('a'*64, 'A')
        ab.validate_launch(cfg, 'a'*64, ab.RUNS['A'])
        for mutate in (
            lambda x: x.update(max_new_controller_calls=1110),
            lambda x: x.update(import_historical_work=True),
            lambda x: x.update(target_run_id='another-run'),
            lambda x: x['survey_ab']['survey_options'].update(survey_boundary_policy='sentence_v1'),
            lambda x: x['survey_ab'].update(arm='C')):
            changed = deepcopy(cfg); mutate(changed)
            with self.subTest(changed=changed), self.assertRaises((ValueError, KeyError)):
                ab.validate_launch(changed, 'a'*64, ab.RUNS['A'])

    def test_closed_grants_never_reset_history_and_b_requires_matching_terminal_a(self):
        owners = MemoryOwners({'old-independent-case': {'unknown': True}})
        with self.assertRaisesRegex(RuntimeError, 'terminal A'):
            ab.claim(owners, ab.launch('a'*64, 'B'), 'a'*24)
        grant = ab.claim(owners, ab.launch('a'*64, 'A'), 'a'*24)
        self.assertEqual(owners.get('old-independent-case'), {'unknown': True})
        self.assertFalse(ab.finish(owners, ab.launch('a'*64, 'A'), {'status': 'unknown'}))
        self.assertIsNone(owners.get(ab.terminal_key('A')))
        self.assertTrue(ab.finish(owners, ab.launch('a'*64, 'A'), {'status': 'partial', 'error': None}))
        owners.entries.pop('global-cpu-owner')
        with self.assertRaisesRegex(RuntimeError, 'already admitted'):
            ab.claim(owners, ab.launch('a'*64, 'A'), 'a'*24)
        with self.assertRaisesRegex(RuntimeError, 'same bundle'):
            ab.claim(owners, ab.launch('b'*64, 'B'), 'b'*24)
        second = ab.claim(owners, ab.launch('a'*64, 'B'), 'a'*24)
        self.assertNotEqual(grant['key'], second['key'])
        self.assertEqual(second['value']['controller_requests'], 1109)

    def test_existing_global_owner_is_preserved(self):
        owners = MemoryOwners({'global-cpu-owner': {'uncertain': 'old'}})
        with self.assertRaises(RuntimeError):
            ab.claim(owners, ab.launch('a'*64, 'A'), 'a'*24)
        self.assertNotIn(ab.grant_key('A'), owners.entries)

    def test_failure_or_unknown_usage_never_authorizes_next_arm(self):
        for result in ({'status': 'failure'}, {'status': 'partial', 'error': {'type': 'X'}},
                       {'status': 'partial', 'unknown_cost': {'input_tokens': True}},
                       {'status': 'complete', 'unknown_cost': {'output_tokens': True}}):
            owners = MemoryOwners({})
            self.assertFalse(ab.finish(owners, ab.launch('a'*64, 'A'), result))
            self.assertFalse(owners.entries)

    def test_exact_arm_specs_only_change_survey_options_and_reject_tampering(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            base = Path(directory); manifest = current_manifest()
            mp = base/'manifest.json'; write_once(mp, manifest)
            original = archived_spec(ROOT, mp, base/'w', authorized=True)
            for arm in ab.RUNS:
                spec = archived_spec(ROOT, mp, base/'w', authorized=True, survey_arm=arm)
                fresh._validate_reconstruction(spec, manifest, ROOT, base/'w', allow_execution=True)
                stripped = deepcopy(spec); stripped.pop('survey_ab')
                stripped['options'] = deepcopy(original['options'])
                self.assertEqual(stripped, original)
                self.assertEqual(spec['options']['survey_read_order'], ab.OPTIONS[arm]['survey_read_order'])
                bad = deepcopy(spec); bad['options']['survey_max_primary_windows'] = 3
                with self.assertRaises(ValueError):
                    fresh._validate_reconstruction(bad, manifest, ROOT, base/'w', allow_execution=True)

    def test_accounting_keeps_retry_unknown_and_unassessed_source(self):
        # Protocol fixture, not a legal case or a model decision.
        payload = json.dumps({'m6': {'source_survey': {'phase': 'survey'}}})
        admissions = [{'kind': 'request_admitted', 'request_id': str(i), 'payload': payload,
            'at_utc': f'2026-12-01T00:00:0{i}+00:00', 'admitted_input_tokens': 100,
            'retry_of': '0' if i else None,
            'excerpts': [{'case_id': 'A', 'source_hash': 'sha', 'span_bytes': [0, 3]}]} for i in (0, 1)]
        result = {'kind': 'request_result', 'request_id': '0', 'at_utc': '2026-12-01T00:00:01+00:00',
            'status': 'malformed', 'received_response': True, 'input_tokens': 10,
            'output_tokens': 3, 'provider_latency_ms': 12, 'transport_elapsed_ms': 15}
        engine = SimpleNamespace(events=lambda: [*admissions, result],
            harness=SimpleNamespace(identity=SimpleNamespace(query_id='A', query_source_hash='sha'),
                query_paragraphs=[{'handle': 'p1', 'span_bytes': [0, 3]}]),
            context=lambda: {'survey': {'skipped': []}, 'source_gate': {}})
        audit = survey_audit.collect(engine); row = audit['by_phase']['survey']
        self.assertEqual((row['requests'], row['retries'], row['known_input_tokens']), (2, 1, 10))
        self.assertIsNone(row['input_tokens']); self.assertEqual(row['missing_results'], 1)
        self.assertEqual(audit['coverage']['assessed_bytes'], 0)
        self.assertEqual(audit['coverage']['exposed_bytes'], 3)

    def test_actual_new_b_worker_validates_options_previews_and_exports_unknown_admission(self):
        with TemporaryDirectory(prefix='sab', dir=ROOT/'cache') as directory:
            base = Path(directory); work = base/'w'; work.mkdir()
            manifest = current_manifest(); mp = base/'manifest.json'; write_once(mp, manifest)
            spec = archived_spec(ROOT, mp, work, authorized=True, survey_arm='B')
            def no_provider(engine, transport, trace, **kwargs):
                self.assertEqual(engine.survey_read_order, 'mechanical_need_observe_v1')
                self.assertEqual(engine.survey_pack_mode, 'multi_span_v1')
                before = engine.state().usage()['requests']
                preview = engine.prepare(admit=False)
                self.assertEqual(preview['status'], 'ready')
                self.assertEqual(engine.state().usage()['requests'], before)
                self.assertLessEqual(preview['input_tokens'], 8500)
                engine.prepare(admit=True)
            with (patch.object(socket.socket, 'connect', side_effect=AssertionError('No network')),
                    patch('pipeline_v2.sparse_bm25.index.load_plan', side_effect=frozen_local_plan),
                    patch.object(live, 'run_loop', side_effect=no_provider)):
                result = worker.execute(spec, ROOT, work, lambda _: None, manifest=manifest,
                    max_new_controller_calls=1109, allow_materialization=True)
            self.assertIsNone(result['error'])
            from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
            review = read_json(work/'terminal-review.json')
            self.assertEqual(review['survey_ab'], ab.contract('B'))
            self.assertEqual(review['survey_audit']['by_phase']['survey']['requests'], 1)
            self.assertEqual(review['survey_audit']['by_phase']['survey']['missing_results'], 1)
            self.assertEqual(review['survey_audit']['coverage']['assessed_bytes'], 0)


if __name__ == '__main__':
    main()
