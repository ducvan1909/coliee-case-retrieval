"""Replay and restart tests for the user-authorized abandonment of request95.

The sealed B source is read-only. Ledger writes and abandonment markers are
created only under a disposable cache directory; no provider is called.
"""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import shutil
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, encode, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime import abandoned_generation as abandoned
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal, UnknownEffectError
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_live_checkpoint_core import (
    ROOT, SOURCE_WORK, SOURCE_MANIFEST, SOURCE_EXPORT, SOURCE_INSPECTION,
    TERMINAL_PROOF, _require_sources,
    _critical_source_snapshot,
)


class SimulatedCrash(RuntimeError):
    pass


class _LedgerEngine:
    """Durable ledger adapter using actual RunState validation, no inference."""
    def __init__(self, ledger, *, crash_after=None):
        self.harness = SimpleNamespace(ledger=ledger)
        self.crash_after = crash_after
        self.reply_calls = 0
        self.stop_calls = 0
        self.provider_calls = 0
        self.harness._write = self._write

    def _state(self, db=None):
        return RunState(self.harness.ledger.read(db))

    def state(self):
        return self._state()

    def _write(self, db, state, kind, **fields):
        event = Ledger.append(db, kind, **fields)
        state.apply(event)
        return event

    def reply(self, request_id, *, status, error, transport_metadata):
        self.reply_calls += 1
        with self.harness.ledger.writer() as db:
            state = self._state(db)
            if not state.in_flight or state.in_flight['request_id'] != request_id:
                raise HarnessError('stale request in abandonment adapter')
            self._write(db, state, 'request_result', request_id=request_id, status=status,
                received_response=False, error=error, action=None, input_tokens=None,
                output_tokens=None, provider_latency_ms=None, transport_elapsed_ms=None,
                telemetry_error=None, schema_validation=None, raw_model_reply=None,
                transport_metadata=deepcopy(transport_metadata))
        if self.crash_after == 380:
            raise SimulatedCrash('crash after durable unknown receipt')
        self.stop('transport_unknown', status='failure')
        if self.crash_after == 381:
            raise SimulatedCrash('crash after durable transport stop')

    def stop(self, reason, *, status='failure'):
        self.stop_calls += 1
        with self.harness.ledger.writer() as db:
            state = self._state(db)
            if state.final is None:
                self._write(db, state, 'run_stopped', final={
                    'stop_reason': status, 'stop_detail': reason,
                    'fallback': True, 'prediction': None,
                })


class LiveCheckpointAbandonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _require_sources()
        cls.temp = TemporaryDirectory(dir=ROOT / 'cache')
        cls.temp_root = Path(cls.temp.name)
        cls.empty_m3 = cls.temp_root / 'empty-m3'
        cls.empty_m3.mkdir()
        cls.audit = core.audit_source(ROOT, SOURCE_WORK, cls.empty_m3, SOURCE_MANIFEST)
        inspection = read_json(SOURCE_INSPECTION)
        export = read_json(SOURCE_EXPORT)
        cls.contract = core.build_contract(ROOT, SOURCE_WORK, cls.empty_m3, SOURCE_MANIFEST,
            source_tip=export['tip'], source_owner=inspection['owners']['global-cpu-owner'],
            source_grants=inspection['owners'], source_terminal_proof=read_json(TERMINAL_PROOF),
            resolution=abandoned.expected_resolution())
        cls.spec = {'version': core.VERSION, 'live_checkpoint': {'contract': cls.contract}}
        cls.events = deepcopy(cls.audit['events'])
        cls.events[0]['config']['identity']['profile_fingerprint'] = fingerprint(cls.spec)
        cls.request95 = abandoned.REQUEST
        cls.effect95 = abandoned.EFFECT
        cls.payload95 = abandoned.PAYLOAD
        cls.source_work_hash = _critical_source_snapshot(SOURCE_WORK)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'temp'):
            cls.temp.cleanup()

    def fixture(self, *, crash_after=None):
        root = self.temp_root / f'case-{id(self)}-{crash_after}'
        root.mkdir()
        ledger = Ledger(root / 'native/session')
        with ledger.writer() as db:
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                [(row['seq'], encode({key: value for key, value in row.items() if key != 'seq'}))
                 for row in self.events])
            db.commit()
        effects = root / 'effects'
        effects.mkdir()
        shutil.copytree(SOURCE_WORK / 'effects' / self.effect95, effects / self.effect95)
        checkpoint_labels = []
        def checkpoint(label):
            checkpoint_labels.append(label)
            if label == 'approved_generation95_abandonment_durable_before_provider' and crash_after == 382:
                raise SimulatedCrash('crash after durable abandonment event and journal marker')
        engine = _LedgerEngine(ledger, crash_after=crash_after)
        journal = EffectJournal(effects, lambda _label: None)
        return root, ledger, effects, engine, journal, checkpoint, checkpoint_labels

    def assert_completed_transition(self, ledger, effects, engine, journal, *, expected_reply_calls=1):
        events = ledger.read()
        self.assertEqual(len(events), 382)
        self.assertEqual([event['seq'] for event in events[-3:]], [380, 381, 382])
        self.assertEqual([event['kind'] for event in events[-3:]], [
            'request_result', 'run_stopped', 'controller_generation_abandoned'])
        unknown, stop, marker = events[-3:]
        self.assertEqual(unknown['request_id'], self.request95)
        self.assertEqual(unknown['status'], 'unknown')
        self.assertFalse(unknown['received_response'])
        self.assertIsNone(unknown['action'])
        self.assertIsNone(unknown['raw_model_reply'])
        self.assertIsNone(unknown['input_tokens'])
        self.assertIsNone(unknown['output_tokens'])
        self.assertIsNone(unknown['provider_latency_ms'])
        self.assertEqual(unknown['error'], 'generation_result_abandoned_by_user')
        self.assertIsNone(unknown['transport_metadata']['call_id'])
        self.assertTrue(unknown['transport_metadata']['result_abandoned_by_user'])
        self.assertEqual(stop['final']['stop_reason'], 'failure')
        self.assertEqual(stop['final']['stop_detail'], 'transport_unknown')
        self.assertEqual(marker['request_id'], self.request95)

        state = RunState(events)
        usage = state.usage()
        self.assertEqual((usage['requests'], usage['actions']), (95, 94))
        self.assertEqual(usage['unknown_receipts'], 1)
        self.assertEqual(usage['unknown_input_token_requests'], 1)
        self.assertEqual(usage['unknown_output_token_requests'], 1)
        self.assertEqual(usage['charged_input_tokens'], 465531)
        self.assertEqual(usage['charged_output_tokens'], 10872)
        self.assertEqual(usage['unresolved_unknown_receipts'], 0)
        self.assertEqual(usage['unresolved_unknown_input_token_requests'], 0)
        self.assertEqual(usage['unresolved_unknown_output_token_requests'], 0)
        self.assertEqual(usage['abandoned_controller_generations'], 1)
        self.assertNotIn(self.request95, state.action_request_ids)
        self.assertEqual(state.abandoned_controller_generations[self.request95], marker)
        self.assertIsNone(state.in_flight)
        self.assertIsNone(state.final)
        self.assertEqual(engine.provider_calls, 0)

        # The attempt remains as historical effect evidence; only the
        # operational gate is opened after the ledger-bound marker is verified.
        self.assertEqual(len(journal.unresolved()), 1)
        self.assertEqual(journal.blocking_unresolved(), [])
        folder = effects / self.effect95
        self.assertTrue(journal.is_authorized_abandoned(folder))
        saved_marker = read_json(folder / 'abandoned-generation.json')
        self.assertTrue(saved_marker['historical_unknown_preserved'])
        self.assertFalse(saved_marker['reservation_refunded'])
        self.assertFalse(saved_marker['provider_result_received'])
        self.assertEqual(engine.reply_calls, expected_reply_calls)

    def test_explicit_abandonment_appends_unknown_stop_marker_without_refund_or_action(self):
        _, ledger, _, engine, journal, checkpoint, labels = self.fixture()
        proof = abandoned.apply_authorized_abandon(engine, journal, self.spec, checkpoint)
        self.assertEqual(proof['request_id'], self.request95)
        self.assertTrue(proof['historical_unknown_preserved'])
        self.assertFalse(proof['reservation_refunded'])
        self.assertEqual(labels, ['approved_generation95_abandonment_durable_before_provider'])
        self.assert_completed_transition(ledger, journal.directory, engine, journal)

    def test_restart_after_each_durable_cut_finishes_once(self):
        for cut in (380, 381, 382):
            with self.subTest(cut=cut):
                _, ledger, effects, first_engine, first_journal, checkpoint, _ = self.fixture(crash_after=cut)
                with self.assertRaises(SimulatedCrash):
                    abandoned.apply_authorized_abandon(first_engine, first_journal, self.spec, checkpoint)
                self.assertEqual(ledger.latest_seq(), cut)

                restarted = _LedgerEngine(ledger)
                new_journal = EffectJournal(effects, lambda _label: None)
                marker = abandoned.apply_authorized_abandon(
                    restarted, new_journal, self.spec, lambda _label: None)
                rows_after_recovery = ledger.read()
                self.assertEqual(rows_after_recovery[-1]['kind'], 'controller_generation_abandoned')
                self.assertEqual(ledger.latest_seq(), 382)
                # Re-enter again as if the owner restarted after the durable
                # marker; no second unknown receipt, stop, or ledger event.
                second_restart = _LedgerEngine(ledger)
                third_journal = EffectJournal(effects, lambda _label: None)
                again = abandoned.apply_authorized_abandon(
                    second_restart, third_journal, self.spec, lambda _label: None)
                self.assertEqual(again, marker)
                self.assertEqual(ledger.read(), rows_after_recovery)
                self.assertEqual(restarted.reply_calls, 0)
                self.assertEqual(second_restart.reply_calls, 0)
                self.assert_completed_transition(ledger, effects, restarted, third_journal,
                                                 expected_reply_calls=0)

    def test_prepare_authorization_is_scoped_to_the_abandoned_receipt_and_can_be_closed(self):
        _, ledger, _, engine, journal, checkpoint, _ = self.fixture()
        abandoned.apply_authorized_abandon(engine, journal, self.spec, checkpoint)
        close = abandoned.install_prepare_authorization(engine)
        self.assertTrue(engine._continuation_authorization(engine.state()))
        unrelated = engine.state()
        unrelated.last_receipt = {**unrelated.last_receipt, 'request_id': 'unrelated-request'}
        self.assertFalse(engine._continuation_authorization(unrelated))
        unmarked = engine.state()
        unmarked.abandoned_controller_generations = {}
        self.assertFalse(engine._continuation_authorization(unmarked))
        close()
        self.assertIsNone(engine._continuation_authorization)

    def test_only_the_next_ordinal_admission_can_reuse_the_old_payload(self):
        _, ledger, _, engine, journal, checkpoint, _ = self.fixture()
        abandoned.apply_authorized_abandon(engine, journal, self.spec, checkpoint)
        state = engine.state()
        old = state.requests[self.request95]
        self.assertEqual(fingerprint(['native', 'request', 95]), self.request95)
        request96 = fingerprint(['native', 'request', state.usage()['requests'] + 1])
        self.assertNotEqual(request96, self.request95)
        self.assertEqual(state.usage()['requests'] + 1, 96)
        self.assertEqual(self.spec['live_checkpoint']['contract']['remaining_controller_requests'], 1014)
        self.assertEqual(self.spec['live_checkpoint']['contract']['remaining_controller_actions'], 1015)
        self.assertEqual(self.spec['live_checkpoint']['contract']['remaining_helper_requests'],
                         {'embedding': 5, 'reranker': 6})

        # Simulate a new admission with identical prompt bytes in the disposable
        # ledger; it consumes the next reserved request slot and does not act on
        # request95. Main's worker test covers real Engine.prepare wiring.
        admission = {key: value for key, value in old.items()
                     if key not in ('seq', 'kind', 'at_utc', 'request_id')}
        admission.update(request_id=request96, retry_of=None)
        with ledger.writer() as db:
            state = engine._state(db)
            engine._write(db, state, 'request_admitted', **admission)
        after = engine.state()
        self.assertEqual(after.in_flight['request_id'], request96)
        self.assertEqual(after.in_flight['payload'], old['payload'])
        self.assertEqual((after.usage()['requests'], after.usage()['actions']), (96, 94))
        self.assertEqual(after.usage()['unknown_receipts'], 1)
        self.assertEqual(after.usage()['charged_input_tokens'], 467435)
        self.assertEqual(after.usage()['charged_output_tokens'], 11896)
        self.assertNotIn(self.request95, after.action_request_ids)

    def test_wrong_authorization_or_posted_provider_identity_cannot_be_abandoned(self):
        _, ledger, effects, engine, journal, checkpoint, _ = self.fixture()
        altered = deepcopy(self.spec)
        altered['live_checkpoint']['contract']['resolution']['authorization']['scope'] = 'refund'
        with self.assertRaisesRegex(HarnessError, 'exact approved source/resolution'):
            abandoned.apply_authorized_abandon(engine, journal, altered, checkpoint)
        self.assertEqual(ledger.latest_seq(), 379)

        folder = effects / self.effect95
        (folder / 'submission.json').write_text('{"call_id":"fc-arrived-later"}', encoding='utf-8')
        with self.assertRaisesRegex(UnknownEffectError, 'provider identity/result'):
            abandoned.apply_authorized_abandon(engine, journal, self.spec, checkpoint)
        self.assertEqual(ledger.latest_seq(), 379)
        self.assertEqual(self.source_work_hash, _critical_source_snapshot(SOURCE_WORK))


if __name__ == '__main__':
    unittest.main()
