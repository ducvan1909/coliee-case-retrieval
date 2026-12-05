"""Native six-pair protocol integration with a local scripted controller only."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_citation_last import core, live
from pipeline_v2.experiments.cm4_citation_p2.tests.test_native import Controller as P2Controller
from pipeline_v2.experiments.cm4_review_replay.tests import test_review_replay as fixtures


class LastController(P2Controller):
    """Reuses the local protocol script; its labels are synthetic, not expected outcomes."""
    instances = []


@unittest.skipUnless(fixtures.HAS_INPUT, 'Frozen local corpus/retrieval unavailable')
class NativeLastTests(unittest.TestCase):
    def test_preview_is_not_received_and_pending_closure_is_preserved(self):
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory = Path(temporary) / 'preview'
            with patch.object(live, 'ModalQwenTransport', LastController):
                live.prepare(fixtures.ROOT, directory)
                plan, snapshot = live.load_prepared(directory)
                with live.runtime(fixtures.ROOT, directory, snapshot, plan) as (engine, _):
                    first = engine.prepare(admit=False)
                    ref = next(ref for ref, value in first['manifest']['handles'].items()
                               if value.get('kind') == 'candidate')
                    engine.step({'action': 'open_candidate_passages', 'args': {'candidate_ref': ref}})
                    context = engine.context()
                    preview = engine.prepare(admit=False)
                    refs = {r['ref'] for r in preview['manifest']['excerpts']}
                    self.assertTrue(refs)
                    self.assertFalse(refs & engine.state().delivered)
                    engine.prepare(admit=False)
                    self.assertEqual(engine.context(), context)
                    self.assertFalse(refs & engine.state().delivered)
                    engine.step({'action': 'return_to_candidates', 'args': {'reason': 'Keep evidence insufficient.'}})
                    self.assertTrue(refs <= engine.state().delivered)
                    engine.step({'action': 'conclude_search_query', 'args': {'reason': 'Model says no candidates match.'}})
                    closure = next(iter(engine.context()['query_conclusions'].values()))
                    self.assertEqual(closure['outcome'], 'partially_resolved')
                    self.assertTrue(closure['canonical_summary']['pending'])
                    self.assertEqual(closure['canonical_summary']['relation_counts']['cites_other'], 0)
                    self.assertEqual(closure['model_reason'], 'Model says no candidates match.')
                    self.assertNotEqual(closure['reason'], closure['model_reason'])
                    self.assertFalse(engine.context().get('citation_edges'))

    def test_six_pair_run_receipts_evidence_summary_and_boundary(self):
        LastController.instances.clear()
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory = Path(temporary) / 'last'
            with patch.object(live, 'ModalQwenTransport', LastController), redirect_stdout(io.StringIO()):
                prepared = live.prepare(fixtures.ROOT, directory)
                self.assertEqual(prepared['provider_calls'], 0)
                plan, snapshot = live.load_prepared(directory)
                full = core.read(directory / 'full_import.json')
                self.assertEqual(snapshot['survey'], full['survey'])
                self.assertEqual(len(snapshot['jobs']), 6)
                self.assertEqual(len(snapshot['experiment_scope']['pairs']), 6)

                result = live.run(directory)

            scope = result['scope']
            self.assertTrue(scope['safe_boundary'])
            self.assertTrue(scope['experiment_scope_complete'])
            self.assertTrue(scope['experiment_review_complete'])
            self.assertFalse(scope['native_case_complete'])
            self.assertIsNone(result['native_final'])
            self.assertEqual(scope['final_candidate_pairs'], 6)
            self.assertEqual(scope['expected_candidate_pairs'], 6)
            self.assertEqual(scope['pending_candidate_pairs'], 0)
            self.assertEqual(scope['out_of_scope_permits'], 52)
            self.assertEqual(scope['out_of_scope_pairs'], 284)
            self.assertEqual(len(result['edges']), 6)
            self.assertEqual({row['candidate_id'] for row in result['edges']},
                             {job['selected'][0]['case_id'] for job in snapshot['jobs']})
            self.assertEqual(len({row['query_id'] for row in result['edges']}), 6)
            admitted = {row['request_id']: row for row in Ledger(directory / 'session').read()
                        if row['kind'] == 'request_admitted'}

            # A raw local receipt is generated for every controller call. Test only its admitted body.
            controller = LastController.instances[-1]
            self.assertEqual(len(controller.calls), result['usage']['requests'])
            self.assertEqual(len(controller.receipts), result['usage']['requests'])
            received = {}
            final_calls = {}
            for call in controller.calls:
                body = call['body']
                context = body.get('m6', {})
                case = context.get('cm_context', {}).get('candidate_id')
                metadata = context.get('automatic_evidence')
                if case and metadata:
                    received.setdefault(case, []).append((body, metadata))
                if case and call['action'].get('action') == 'conclude_candidate':
                    final_calls[case] = call
            self.assertEqual({job['selected'][0]['case_id'] for job in snapshot['jobs']}, set(received))
            self.assertEqual({job['selected'][0]['case_id'] for job in snapshot['jobs']}, set(final_calls))
            for case, deliveries in received.items():
                # The actual final decision request must carry the automatic packet too.
                body = final_calls[case]['body']
                metadata = body['m6']['automatic_evidence']
                excerpts = {row['ref']: row for row in body.get('excerpts', [])}
                canonical = admitted[final_calls[case]['request_id']]['excerpts']
                self.assertTrue(any(row['case_id'] != case and list(row['span_bytes']) == metadata['original_A_anchor']
                                    for row in canonical))
                for span in metadata['original_B_hits']:
                    self.assertTrue(any(row['case_id'] == case and list(row['span_bytes']) == span for row in canonical))
                for row in canonical:
                    raw = (fixtures.ROOT / 'data/task1_train_files_2026/cases' / row['case_id']).read_bytes()
                    self.assertEqual(row['source_hash'], sha256(raw).hexdigest())
                    self.assertEqual(row['text'].encode('utf-8'), raw[slice(*row['span_bytes'])])
                    self.assertEqual(row['text_sha256'], sha256(row['text'].encode('utf-8')).hexdigest())
                roles = body.get('m6', {}).get('identity_check', {}).get('roles', {})
                if roles:
                    self.assertTrue(roles.get('a_refs'))
                    self.assertTrue(set(roles['a_refs']) <= set(excerpts))
                    self.assertTrue(set(roles.get('b_rule_refs', [])) <= set(excerpts))
                    self.assertTrue(set(roles.get('b_identity_refs', [])) <= set(excerpts))
                    self.assertTrue(all(excerpts[ref]['case_id'] != case for ref in roles['a_refs']))
                    self.assertTrue(all(excerpts[ref]['case_id'] == case
                                        for ref in roles.get('b_rule_refs', []) + roles.get('b_identity_refs', [])))

            # These are literal-source delivery checks for disputed examples, not expected decisions.
            q49 = final_calls['087624.txt']['body']
            self.assertTrue(any('per Dube, J., at para. 9' in row['text']
                                for row in q49.get('excerpts', [])
                                if row['case_id'] != '087624.txt'))
            q56 = final_calls['024069.txt']['body']
            self.assertTrue(any('expert evidence on photorefractive keratectomy' in row['text']
                                for row in q56.get('excerpts', [])
                                if row['case_id'] == '024069.txt'))
            q39 = final_calls['008851.txt']['body']
            raw_q39 = (fixtures.ROOT / 'data/task1_train_files_2026/cases/008851.txt').read_bytes()
            self.assertTrue(any(row['case_id'] == '008851.txt' and row['span_bytes'][1] == len(raw_q39)
                                for row in q39.get('excerpts', [])))

            # Canonical closure is a projection of accepted model records, retaining unresolved and raw model reason.
            query_closures = result['context'].get('query_conclusions', {})
            self.assertEqual(len(query_closures), 6)
            saw_unresolved = False
            for query_id, row in query_closures.items():
                summary = row['canonical_summary']
                self.assertEqual(row['model_reason'], 'Local lifecycle scope; not semantic assessment.')
                self.assertEqual(summary['model_query_reason'], row['model_reason'])
                self.assertEqual(summary['origin'], 'persisted_accepted_records_only; no new citation judgment')
                for case, accepted in summary['accepted_conclusions'].items():
                    self.assertIn(accepted['citation_relation'], ('cites_B', 'cites_other', 'unresolved'))
                    self.assertEqual(accepted['reason'], next(
                        edge['reason'] for edge in result['edges']
                        if edge['query_id'] == query_id and edge['candidate_id'] == case))
                    if accepted['citation_relation'] == 'unresolved':
                        saw_unresolved = True
                        self.assertIn(case, summary['unresolved'])
                self.assertFalse(summary['pending'])
            self.assertTrue(saw_unresolved)

            # Resume after a sealed completion must not issue another request.
            before = result['usage']['requests']
            repeated = live.run(directory)
            self.assertEqual(repeated['usage']['requests'], before)
            self.assertEqual(repeated['ledger_binding'], result['ledger_binding'])

    def test_unknown_admission_is_not_resent(self):
        from pipeline_v2.experiments.cm4_review_replay.tests.test_review_replay import UnknownController
        UnknownController.instances.clear()
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory = Path(temporary) / 'unknown'
            with patch.object(live, 'ModalQwenTransport', UnknownController), redirect_stdout(io.StringIO()):
                live.prepare(fixtures.ROOT, directory)
                for _ in range(2):
                    try:
                        live.run(directory)
                    except HarnessError:
                        pass
                self.assertEqual(sum(len(instance.calls) for instance in UnknownController.instances), 1)
                status = live.inspect(directory)
                self.assertLess(status['provider_requests'], status['planned_pairs'])
                self.assertFalse(status.get('experiment_scope_complete', False))


if __name__ == '__main__':
    unittest.main()
