import copy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

from pipeline_v2.reviews.cm4_q43b_native_read.build_inputs import validate_prefix
from pipeline_v2.experiments.cm4_q43b_native_read.core import verify_prefix


class PrefixTests(unittest.TestCase):
    def fixture(self, root):
        ledger = root / 'events.sqlite3'
        events = [dict(seq=1, kind='source_recorded', source_hash='fixture-source'),
                  dict(seq=2, kind='request_admitted', request_id='fixture-request')]
        with closing(sqlite3.connect(ledger)) as db:
            db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, record TEXT)')
            for row in events:
                db.execute('INSERT INTO events VALUES (?,?)', (row['seq'], json.dumps({k: v for k, v in row.items() if k != 'seq'})))
            db.commit()
        return ledger, sha256(ledger.read_bytes()).hexdigest(), dict(events=events[:1]), events[1]

    def test_pinned_prefix_is_exact_and_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ledger, digest, prior, admission = self.fixture(root)
            validate_prefix(ledger, digest, prior, admission)
            self.assertEqual(sha256(ledger.read_bytes()).hexdigest(), digest)
            self.assertEqual([p.name for p in root.iterdir()], ['events.sqlite3'])

    def test_same_length_prior_state_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            ledger, digest, prior, admission = self.fixture(Path(temporary))
            prior['events'][0]['source_hash'] = 'another-source'
            with self.assertRaisesRegex(AssertionError, 'prefix differs'):
                validate_prefix(ledger, digest, prior, admission)

    def test_future_or_wrong_admission_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            ledger, digest, prior, admission = self.fixture(Path(temporary))
            wrong = copy.deepcopy(admission)
            wrong['request_id'] = 'another-request'
            with self.assertRaisesRegex(AssertionError, 'Admission differs'):
                validate_prefix(ledger, digest, prior, wrong)
            prior['events'].append(admission)
            with self.assertRaisesRegex(AssertionError, 'prefix differs'):
                validate_prefix(ledger, digest, prior, admission)

    def test_different_database_digest_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            ledger, digest, prior, admission = self.fixture(Path(temporary))
            with self.assertRaisesRegex(AssertionError, 'locked evaluation'):
                validate_prefix(ledger, '0' * 64, prior, admission)

    def test_native_helper_rejects_missing_reordered_or_future_state(self):
        records = [dict(seq=1, kind='source_recorded'), dict(seq=2, kind='permission_recorded'),
                   dict(seq=3, kind='request_admitted', request_id='current')]
        prior = dict(events=copy.deepcopy(records[:2]))
        self.assertTrue(verify_prefix(prior, records[2], records))
        for changed in [records[:1], list(reversed(records[:2])), records]:
            with self.assertRaises(ValueError):
                verify_prefix(dict(events=changed), records[2], records)
        wrong = dict(records[2], request_id='stale')
        with self.assertRaises(ValueError):
            verify_prefix(prior, wrong, records)

    def test_native_helper_rejects_invalid_or_duplicate_admission(self):
        records = [dict(seq=1, kind='source_recorded'), dict(seq=2, kind='request_admitted')]
        prior = dict(events=records[:1])
        for cutoff in [0, -1, True, '2']:
            with self.assertRaises(ValueError):
                verify_prefix(prior, dict(records[1], seq=cutoff), records)
        with self.assertRaises(ValueError):
            verify_prefix(prior, records[1], records + [records[1]])
