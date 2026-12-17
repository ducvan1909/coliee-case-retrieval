"""Seeded source-oracle, rollback, late-journal and derived-cache regressions."""
from copy import deepcopy
from contextlib import closing
import json
import os
from pathlib import Path
import random
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import compact_profile_telemetry as telemetry
from pipeline_v2.reviews.cm4_quality_q2_3d.synthetic_fixture import Fixture


class IncrementalTelemetryTests(unittest.TestCase):
    def check(self, fixture):
        actual = telemetry.collect(fixture, fixture.transport)
        metrics = deepcopy(fixture.last_compact_profile_telemetry_metrics)
        self.assertEqual(actual, telemetry.collect_full(fixture, fixture.transport))
        return actual, metrics

    def test_seeded_differential_at_every_checkpoint(self):
        for mode in ('MISSING', 'OFF', 'CORE', 'CORE_WITH_JUDGES'):
            for seed in (7, 41, 2026):
                with self.subTest(mode=mode, seed=seed), TemporaryDirectory() as directory:
                    fixture = Fixture(directory, mode)
                    rng = random.Random(seed)
                    self.check(fixture)
                    for step in range(40):
                        ids = list(fixture.canonical.requests)
                        operation = rng.randrange(7) if ids else 0
                        if operation == 0:
                            fixture.add_requests(1)
                        else:
                            request_id = rng.choice(ids)
                            if operation == 1:
                                fixture.attempt(request_id, rng.randrange(3), response=bool(step % 2))
                            elif operation == 2:
                                fixture.receipt(request_id, 'success' if step % 2 else 'unknown')
                            elif operation == 3:
                                fixture.close_cache()  # restart: derived RAM cache discarded
                            elif operation == 4:
                                fixture.attempt(request_id, 3, valid=False)
                            elif operation == 5:
                                folder = fixture.transport.directory / (request_id + '-retry-invalid')
                                folder.mkdir(exist_ok=True)
                        self.check(fixture)
                    fixture.close_cache()

    def test_noop_does_not_read_manifests_or_full_history(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            fixture.add_requests(25)
            self.check(fixture)
            with patch.object(fixture, '_manifest', side_effect=AssertionError('unchanged manifest reread')):
                actual = telemetry.collect(fixture, fixture.transport)
            self.assertEqual(actual['admitted_requests'], 25)
            metrics = fixture.last_compact_profile_telemetry_metrics
            self.assertEqual(metrics['event_rows_read'], 0)
            self.assertEqual(metrics['request_rows_recomputed'], 0)
            self.assertLessEqual(metrics['anchor_rows_read'], 2)

    def test_one_suffix_request_reads_only_changed_request(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            fixture.add_requests(20)
            self.check(fixture)
            fixture.add_requests(1)
            _, metrics = self.check(fixture)
            self.assertEqual(metrics['event_rows_read'], 1)
            self.assertEqual(metrics['request_rows_recomputed'], 1)

    def test_late_physical_changes_after_success_and_unknown(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            request_id = fixture.add_requests(1)[0]['request_id']
            self.check(fixture)
            fixture.attempt(request_id)
            result, metrics = self.check(fixture)
            self.assertEqual(result['attempt_submission_unknown'], 1)
            self.assertEqual(metrics['event_rows_read'], 0)
            fixture.receipt(request_id, 'success')
            self.check(fixture)
            fixture.response(request_id)
            result, metrics = self.check(fixture)
            self.assertEqual(result['response_observed_attempts'], 1)
            self.assertEqual(metrics['event_rows_read'], 0)
            fixture.attempt(request_id, 1)
            result, _ = self.check(fixture)
            self.assertEqual(result['physical_attempt_records'], 2)
            fixture.response(request_id, 1, status=503)
            self.check(fixture)
            (fixture.transport.directory / (request_id + '-retry1') / 'response.json').unlink()
            result, _ = self.check(fixture)
            self.assertEqual(result['attempt_submission_unknown'], 1)

    def test_actual_reconciliation_unknown_to_success(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            request_id = fixture.add_requests(1)[0]['request_id']
            fixture.receipt(request_id)
            result, _ = self.check(fixture)
            self.assertEqual(result['requests'][0]['logical_outcome'], 'unknown')
            fixture.reconcile(request_id)
            result, _ = self.check(fixture)
            self.assertEqual(result['requests'][0]['logical_outcome'], 'success')
            self.assertEqual(result['admitted_requests'], 1)

    def test_manifest_delete_corrupt_restore_and_detached_summary(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            admission = fixture.add_requests(1)[0]
            original, _ = self.check(fixture)
            original['requests'][0]['fields'].clear()
            original['admitted_requests'] = 999
            path = fixture.directory / admission['cm_manifest_path']
            raw = path.read_bytes()
            path.unlink()
            result, _ = self.check(fixture)
            self.assertEqual(result['unobserved_requests'], 1)
            path.write_bytes(b'{}')
            self.check(fixture)
            path.write_bytes(raw)
            result, _ = self.check(fixture)
            self.assertEqual(result['included_requests'], 1)

    def test_corrupt_rows_cursor_version_and_native_cache_state(self):
        for mutation in ('row', 'row_none', 'row_swap', 'cursor', 'binding', 'request_membership', 'receipt'):
            with self.subTest(mutation=mutation), TemporaryDirectory() as directory:
                fixture = Fixture(directory)
                request_id = fixture.add_requests(2)[0]['request_id']
                fixture.receipt(request_id)
                self.check(fixture)
                cache = fixture._compact_profile_telemetry_cache
                if mutation == 'row':
                    encoded, checksum = cache.rows[request_id]
                    cache.rows[request_id] = (encoded.replace('unknown', 'success'), checksum)
                elif mutation == 'row_none':
                    cache.rows[request_id] = None
                elif mutation == 'row_swap':
                    other_id = next(key for key in cache.rows if key != request_id)
                    cache.rows[request_id] = cache.rows[other_id]
                elif mutation == 'cursor':
                    cache.cursor += 100
                elif mutation == 'binding':
                    cache.binding = ('future-version',)
                elif mutation == 'request_membership':
                    cache.state.requests.pop(request_id)
                else:
                    cache.state.receipts[request_id]['status'] = 'success'
                    fixture.attempt(request_id)
                self.check(fixture)

    def test_folder_index_preserves_filesystem_glob_case_semantics(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            request_id = fixture.add_requests(1)[0]['request_id']
            self.check(fixture)
            (fixture.transport.directory / (request_id.upper() + '-RETRY-invalid')).mkdir()
            actual, _ = self.check(fixture)
            expected = int(os.path.normcase('A') == os.path.normcase('a'))
            self.assertEqual(actual['invalid_attempt_paths'], expected)

    def test_old_same_request_row_cannot_rollback_derived_checkpoint(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            request_id = fixture.add_requests(1)[0]['request_id']
            self.check(fixture)
            old = fixture._compact_profile_telemetry_cache.rows[request_id]
            fixture.attempt(request_id, response=True)
            result, _ = self.check(fixture)
            self.assertEqual(result['physical_attempt_records'], 1)
            fixture._compact_profile_telemetry_cache.rows[request_id] = old
            result, _ = self.check(fixture)
            self.assertEqual(result['physical_attempt_records'], 1)

    def test_cross_run_cache_and_unsupported_trigger_are_not_trusted(self):
        with TemporaryDirectory() as directory:
            first = Fixture(Path(directory) / 'first')
            first.add_requests(1)
            self.check(first)
            second = Fixture(Path(directory) / 'second', 'CORE_WITH_JUDGES')
            second.add_requests(2)
            second._compact_profile_telemetry_cache = first._compact_profile_telemetry_cache
            result, metrics = self.check(second)
            self.assertEqual(result['admitted_requests'], 2)
            self.assertEqual(metrics['path'], 'cold_rebuild')
            with closing(sqlite3.connect(second.directory / 'events.sqlite3')) as db, db:
                db.execute('DROP TRIGGER events_no_update')
            _, metrics = self.check(second)
            self.assertEqual(metrics['path'], 'full_fallback')

    def test_same_count_prefix_rewrite_uses_fresh_source_oracle(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            event = fixture.add_requests(2)[0]
            before, _ = self.check(fixture)
            with closing(sqlite3.connect(fixture.directory / 'events.sqlite3')) as db, db:
                trigger = db.execute("SELECT sql FROM sqlite_master WHERE name='events_no_update'").fetchone()[0]
                db.execute('DROP TRIGGER events_no_update')
                record = json.loads(db.execute('SELECT record FROM events WHERE seq=?', (event['seq'],)).fetchone()[0])
                record['cm_context']['revision'] += 100
                db.execute('UPDATE events SET record=? WHERE seq=?', (json.dumps(record), event['seq']))
                db.execute(trigger)
            # Deliberately do not refresh fixture.state(): this catches shared stale-oracle bugs.
            after, metrics = self.check(fixture)
            self.assertNotEqual(before, after)
            self.assertEqual(after['unobserved_requests'], 1)
            self.assertGreater(metrics['event_rows_read'], 0)

    def test_rollback_truncate_and_same_count_database_replacement(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            fixture.add_requests(2)
            path = fixture.directory / 'events.sqlite3'
            backup = path.read_bytes()
            self.check(fixture)
            fixture.add_requests(2)
            self.check(fixture)
            path.write_bytes(backup)
            result, _ = self.check(fixture)
            self.assertEqual(result['admitted_requests'], 2)
            replacement = path.with_name('replacement.sqlite3')
            replacement.write_bytes(backup)
            replacement.replace(path)
            self.check(fixture)

    def test_run_mode_transport_change_and_unsupported_source_fallback(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            fixture.add_requests(2)
            self.check(fixture)
            fixture.compact_case_profile = None
            self.check(fixture)
            fixture.transport.api = {'version': 'different-formatter-binding'}
            self.check(fixture)
            del fixture._runtime
            del fixture.harness
            _, metrics = self.check(fixture)
            self.assertEqual(metrics['path'], 'full_fallback')

    def test_snapshot_crash_resume_tamper_never_reuses_disk_cursor(self):
        with TemporaryDirectory() as directory:
            fixture = Fixture(directory)
            fixture.add_requests(1)
            result, _ = self.check(fixture)
            path = Path(directory) / 'telemetry.json'
            telemetry.write_snapshot(path, result)
            fixture.add_requests(1)
            result, _ = self.check(fixture)
            with patch('pipeline_v2.retrieval.common.write_json', side_effect=OSError('synthetic crash')):
                with self.assertRaises(OSError):
                    telemetry.write_snapshot(path, result)
            self.assertEqual(telemetry.read_snapshot(path)['admitted_requests'], 1)
            fixture.close_cache()
            result, metrics = self.check(fixture)
            self.assertEqual(result['admitted_requests'], 2)
            self.assertEqual(metrics['path'], 'cold_rebuild')
            path.write_text('{broken')
            with self.assertRaises((ValueError, json.JSONDecodeError)):
                telemetry.read_snapshot(path)
            self.check(fixture)

    def test_same_process_cancel_discards_uncommitted_cursor_state(self):
        for cancellation in (KeyboardInterrupt, SystemExit):
            with self.subTest(cancellation=cancellation.__name__), TemporaryDirectory() as directory:
                fixture = Fixture(directory)
                fixture.add_requests(1)
                self.check(fixture)
                fixture.add_requests(1)
                with patch.object(telemetry, '_collect_state', side_effect=cancellation):
                    with self.assertRaises(cancellation):
                        telemetry.collect(fixture, fixture.transport)
                self.assertIsNone(fixture._compact_profile_telemetry_cache)
                result, metrics = self.check(fixture)
                self.assertEqual(result['admitted_requests'], 2)
                self.assertEqual(metrics['path'], 'cold_rebuild')


if __name__ == '__main__':
    unittest.main()
