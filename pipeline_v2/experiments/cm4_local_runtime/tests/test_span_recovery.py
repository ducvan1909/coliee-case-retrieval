"""Offline recovery admission rejects unrelated drift and artifact overwrite."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.cm4_local_runtime import span_recovery as recovery


CHANGED = 'pipeline_v2/experiments/context_manager_v2/survey_progress.py'
UNCHANGED = 'pipeline_v2/experiments/context_manager_v2/live.py'


def headers():
    plan = {
        'fresh': True, 'inherited_state': False,
        'settings': {'budget': {'max_payload_tokens': 8500}},
        'options': {'loop_guard_mode': 'stop'},
        'helper_bindings': {'embedding': 'pinned-helper'},
        'manifest': {
            'code': {CHANGED: 'old-code', UNCHANGED: 'same-code'},
            'files': {CHANGED: {'sha256': 'old-code', 'bytes': 10},
                      UNCHANGED: {'sha256': 'same-code', 'bytes': 20}},
        },
    }
    old = {'full_query': 'literal query case', 'initial_result': {'excerpts': []},
           'config': {'identity': {'query_id': 'query.txt', 'profile_fingerprint': 'old',
                                   'run_id': 'parent', 'model_fingerprint': 'fixed'},
                      'budget': {'max_payload_tokens': 8500},
                      'cm23': {'code': deepcopy(plan['manifest']['code']),
                               'run_binding': {'local_plan': plan}}}}
    new = deepcopy(old)
    new['config']['identity'].update(profile_fingerprint='new', run_id='child')
    new['config']['cm23']['code'][CHANGED] = 'reviewed-fix'
    new_plan = new['config']['cm23']['run_binding']['local_plan']
    new_plan.update(fresh=False, inherited_state=True, history_source={'version': recovery.VERSION})
    new_plan['manifest']['code'][CHANGED] = 'reviewed-fix'
    new_plan['manifest']['files'][CHANGED] = {'sha256': 'reviewed-fix', 'bytes': 40}
    for mapping in (new['config']['cm23']['code'], new_plan['manifest']['code']):
        mapping[recovery.RECOVERY_MODULE] = 'new-module'
        mapping['pipeline_v2/experiments/cm4_local_runtime/campaign.py'] = 'newly-closed-campaign'
    new_plan['manifest']['files'][recovery.RECOVERY_MODULE] = {'sha256': 'new-module', 'bytes': 30}
    new_plan['manifest']['files']['pipeline_v2/experiments/cm4_local_runtime/campaign.py'] = {
        'sha256': 'newly-closed-campaign', 'bytes': 50}
    return old, new


class SpanRecoveryTests(unittest.TestCase):
    def test_reviewed_code_and_lineage_changes_are_compatible_without_mutating_inputs(self):
        old, new = headers()
        originals = deepcopy((old, new))
        recovery._compatible_headers(old, new)
        self.assertEqual((old, new), originals)

    def test_policy_model_budget_and_target_changes_are_rejected(self):
        for field in ('settings', 'options', 'helper_bindings'):
            with self.subTest(plan_field=field):
                old, new = headers()
                new['config']['cm23']['run_binding']['local_plan'][field] = {'changed': True}
                with self.assertRaisesRegex(ValueError, 'Child plan changed'):
                    recovery._compatible_headers(old, new)
        old, new = headers()
        new['config']['identity']['model_fingerprint'] = 'different-model'
        with self.assertRaisesRegex(ValueError, 'configuration changed'):
            recovery._compatible_headers(old, new)
        old, new = headers()
        new['config']['budget']['max_payload_tokens'] = 9999
        with self.assertRaisesRegex(ValueError, 'configuration changed'):
            recovery._compatible_headers(old, new)

    def test_source_initialization_changes_are_rejected(self):
        for field, value in (('full_query', 'edited query case'),
                             ('initial_result', {'excerpts': ['edited']})):
            with self.subTest(field=field):
                old, new = headers()
                new[field] = value
                with self.assertRaisesRegex(ValueError, 'initialization differs'):
                    recovery._compatible_headers(old, new)

    def test_unapproved_added_removed_and_changed_code_files_are_rejected(self):
        old = {CHANGED: 'old', UNCHANGED: 'same'}
        for new in ({CHANGED: 'new'},
                    {CHANGED: 'new', UNCHANGED: 'tampered'},
                    {**old, 'unreviewed.py': 'added'}):
            with self.subTest(new=new):
                with self.assertRaises(ValueError):
                    recovery._compatible_mapping(old, new)

    def test_child_fresh_reset_or_missing_history_is_rejected(self):
        for field, value in (('fresh', True), ('inherited_state', False), ('history_source', {})):
            with self.subTest(field=field):
                old, new = headers()
                new['config']['cm23']['run_binding']['local_plan'][field] = value
                with self.assertRaisesRegex(ValueError, 'inherit historical state'):
                    recovery._compatible_headers(old, new)

    def test_copy_is_idempotent_and_refuses_partial_or_tampered_child_files(self):
        with TemporaryDirectory() as temp:
            source, target = Path(temp) / 'source', Path(temp) / 'target'
            source.mkdir()
            raw = b'original raw response including cost'
            (source / 'response.json').write_bytes(raw)
            inventory = {'response.json': sha256(raw).hexdigest()}
            recovery._copy_exact(source, target, inventory)
            recovery._copy_exact(source, target, inventory)
            self.assertEqual((target / 'response.json').read_bytes(), raw)
            (target / 'response.json').write_bytes(b'partial')
            with self.assertRaisesRegex(ValueError, 'child import artifact differs'):
                recovery._copy_exact(source, target, inventory)
            self.assertEqual((target / 'response.json').read_bytes(), b'partial')

    def test_source_drift_and_paths_outside_bound_directory_are_rejected(self):
        with TemporaryDirectory() as temp:
            source, target = Path(temp) / 'source', Path(temp) / 'target'
            source.mkdir()
            (source / 'response.json').write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'Parent artifact changed'):
                recovery._copy_exact(source, target, {'response.json': sha256(b'original').hexdigest()})
            with self.assertRaisesRegex(ValueError, 'escapes'):
                recovery._contained(source, '../outside.json')
            with self.assertRaisesRegex(ValueError, 'escapes'):
                recovery._contained(source, '.')

    def test_parent_work_inventory_rejects_extra_attempts_and_empty_helper_directories(self):
        with TemporaryDirectory() as temp:
            case = Path(temp)
            session = case / 'work/native/session'
            session.mkdir(parents=True)
            (session / 'events.sqlite3').write_bytes(b'ledger proof')
            (session / 'writer.sqlite3').write_bytes(b'lock metadata')
            expected = {'work/native/session/events.sqlite3'}
            recovery._check_work_files(case, expected)
            helper = case / 'work/helper-rpc'
            helper.mkdir()
            with self.assertRaisesRegex(ValueError, 'unexpected helper/effect directories'):
                recovery._check_work_files(case, expected)
            helper.rmdir()
            extra = case / 'work/native/openrouter_requests/extra/attempt.json'
            extra.parent.mkdir(parents=True)
            extra.write_bytes(b'new attempt')
            with self.assertRaisesRegex(ValueError, 'new or missing effects'):
                recovery._check_work_files(case, expected)


if __name__ == '__main__':
    unittest.main()
