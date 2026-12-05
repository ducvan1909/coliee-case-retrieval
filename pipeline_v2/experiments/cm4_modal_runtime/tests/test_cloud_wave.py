"""Offline durable helper boundaries; synthetic transport is not model quality."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CheckpointJournal, FatalCheckpointError, HelperCapacityError


class CloudJournalTests(unittest.TestCase):
    def setUp(self):
        self.limits = {'embedding': {'max_requests': 1, 'max_input_tokens': 10}}
        self.payload = {'texts': ['offline']}
        self.key = fingerprint(self.payload)
        self.reservation = {'input_tokens': 3, 'logical_items': 1}

    def test_checkpoint_failure_leaves_admission_without_effect_and_latches(self):
        with TemporaryDirectory() as temp:
            effects = []
            def checkpoint(reason):
                self.assertEqual(reason, 'helper_admitted')
                self.assertTrue((journal.folder(self.key)/'admission.json').exists())
                raise RuntimeError('fixture checkpoint error')
            journal = CheckpointJournal(temp, self.limits, checkpoint)
            with self.assertRaises(FatalCheckpointError):
                journal.submit(self.key, 'embedding', self.payload, self.reservation, effects.append)
            with self.assertRaises(FatalCheckpointError):
                journal.submit(fingerprint(['next']), 'embedding', self.payload, self.reservation, effects.append)
            resumed = CheckpointJournal(temp, self.limits, lambda reason: None)
            with self.assertRaisesRegex(HarnessError, 'no durable call ID'):
                resumed.submit(self.key, 'embedding', self.payload, self.reservation, effects.append)
            self.assertEqual(effects, [])
            self.assertEqual(len(resumed.admissions()), 1)

    def test_checkpoint_order_same_call_recovery_and_global_budget(self):
        with TemporaryDirectory() as temp:
            reasons = []
            journal = CheckpointJournal(temp, self.limits, reasons.append)
            journal.submit(self.key, 'embedding', self.payload, self.reservation,
                           lambda value: SimpleNamespace(object_id='fc-offline'))
            raw = {'input_tokens': 3, 'vectors': [[1]], 'remote_elapsed_seconds': .1}
            def validate(value):
                self.assertTrue((journal.folder(self.key)/'raw.json').exists())
                self.assertEqual(reasons[-1], 'helper_raw')
            self.assertEqual(journal.collect(self.key, lambda call: call, validate,
                lambda call, receipt: raw), raw)
            self.assertEqual(reasons, ['helper_admitted', 'helper_spawned', 'helper_raw', 'helper_receipt'])
            resumed = CheckpointJournal(temp, self.limits, lambda reason: None)
            def forbidden(_):
                self.fail('Existing RPC or exhausted global budget must not spawn')
            resumed.submit(self.key, 'embedding', self.payload, self.reservation, forbidden)
            with self.assertRaisesRegex(HarnessError, 'cap before submission'):
                resumed.submit(fingerprint(['other-wave']), 'embedding', self.payload, self.reservation, forbidden)
            self.assertEqual(resumed.usage()['embedding']['physical_requests'], 1)

    def test_raw_checkpoint_failure_keeps_raw_without_invalid_receipt(self):
        with TemporaryDirectory() as temp:
            def checkpoint(reason):
                if reason == 'helper_raw':
                    raise RuntimeError('fixture interrupted upload')
            journal = CheckpointJournal(temp, self.limits, checkpoint)
            journal.submit(self.key, 'embedding', self.payload, self.reservation,
                           lambda value: SimpleNamespace(object_id='fc-offline'))
            with self.assertRaises(FatalCheckpointError):
                journal.collect(self.key, lambda call: call, lambda raw: self.fail('Validation must wait'),
                                lambda call, receipt: {'input_tokens': 3})
            self.assertTrue((journal.folder(self.key)/'raw.json').exists())
            self.assertFalse((journal.folder(self.key)/'receipt.json').exists())

    def test_whole_embedding_burst_capacity_prevents_partial_submission(self):
        with TemporaryDirectory() as temp:
            journal = CheckpointJournal(temp, {'embedding': {'max_requests': 7, 'max_input_tokens': 100}}, lambda reason: None)
            burst = [(fingerprint(['query', i]), {'texts': [str(i)]}, {'input_tokens': 3, 'logical_items': 1}) for i in range(8)]
            with self.assertRaises(HelperCapacityError):
                journal.preflight('embedding', burst)
            self.assertEqual(journal.admissions(), [])

    def test_rank_burst_capacity_counts_existing_same_call_once(self):
        with TemporaryDirectory() as temp:
            journal = CheckpointJournal(temp, {'reranker': {'max_requests': 1, 'max_reserved_tokens': 8192}}, lambda reason: None)
            first = (fingerprint(['rank', 1]), {'query': 'one'}, {'reserved_tokens': 8192, 'logical_items': 1})
            other = (fingerprint(['rank', 2]), {'query': 'two'}, {'reserved_tokens': 8192, 'logical_items': 1})
            with self.assertRaises(HelperCapacityError):
                journal.preflight('reranker', [first, other])
            self.assertEqual(journal.admissions(), [])
            journal.submit(first[0], 'reranker', first[1], first[2], lambda payload: SimpleNamespace(object_id='fc-existing'))
            journal.preflight('reranker', [first, first])
            self.assertEqual(len(journal.admissions()), 1)


if __name__ == '__main__':
    unittest.main()
