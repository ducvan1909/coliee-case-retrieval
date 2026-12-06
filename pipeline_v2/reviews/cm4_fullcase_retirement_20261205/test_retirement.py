from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import retirement as r
from . import run_ag


class Owners(dict):
    def __init__(self, *args, fail_key=None):
        super().__init__(*args)
        self.fail_key, self.writes, self.pops = fail_key, [], []
    def put(self, key, value, skip_if_exists=False):
        self.writes.append(key)
        if key == self.fail_key:
            raise ConnectionError('injected write loss')
        if key in self:
            return False
        self[key] = deepcopy(value)
        return True
    def pop(self, key):
        self.pops.append(key)
        return super().pop(key)


class RetirementTests(unittest.TestCase):
    def setUp(self):
        self.evidence = {'run_id':r.RUN, 'expected_owner':{'run_id':r.OLD,'nonce':'exact'}}
        self.owners = Owners({'global-cpu-owner':deepcopy(self.evidence['expected_owner']), 'preserved-grant':{'x':1}})
        self.proof = {'checkpoint':{'ordinal':2055}, 'last_raw':{'input_tokens':1}, 'preserved_owners':{'preserved-grant':{'x':1}}}
        self.observer = Mock()
        self.specs = [('oldkey',r.OLD,{}), ('recoverykey',r.RUN,{})]
        self.patches = [patch.object(r,'validate_evidence',lambda *args: self.evidence),
                        patch.object(r,'grant_specs',lambda *args:self.specs),
                        patch.object(r,'snapshot',lambda *args,**kwargs:deepcopy(self.proof)),
                        patch.object(r,'collect_cost',lambda *args:{'new_inference_calls':0})]
        for p in self.patches:p.start()
        self.addCleanup(lambda:[p.stop() for p in reversed(self.patches)])

    def test_archive_before_markers_exact_pop_preserves_other_keys(self):
        result = r.retire(self.evidence,self.owners,self.observer)
        self.assertEqual(result['status'],'FULLCASE_INTERRUPTED_OWNER_RELEASED')
        self.assertEqual(self.owners.writes[0],r.ARCHIVE_KEY)
        self.assertEqual(self.owners.pops,['global-cpu-owner'])
        self.assertEqual(self.owners['preserved-grant'],{'x':1})
        self.assertFalse(self.owners[r.ARCHIVE_KEY]['resume_authorized'])
        self.assertIn('oldkey:terminal',self.owners)
        self.assertIn('recoverykey:terminal',self.owners)

    def test_archive_failure_never_pops_or_marks_terminal(self):
        self.owners.fail_key=r.ARCHIVE_KEY
        with self.assertRaises(ConnectionError):r.retire(self.evidence,self.owners,self.observer)
        self.assertFalse(self.owners.pops)
        self.assertNotIn('oldkey:terminal',self.owners)

    def test_half_applied_marker_reuses_archive_without_reset(self):
        self.owners.fail_key='recoverykey:terminal'
        with self.assertRaises(ConnectionError):r.retire(self.evidence,self.owners,self.observer)
        archive=deepcopy(self.owners[r.ARCHIVE_KEY])
        self.assertFalse(self.owners.pops)
        self.owners.fail_key=None
        r.retire(self.evidence,self.owners,self.observer)
        self.assertEqual(self.owners[r.ARCHIVE_KEY],archive)
        r.retire(self.evidence,self.owners,self.observer)
        self.assertEqual(self.owners.pops,['global-cpu-owner'])

    def test_changed_owner_never_released(self):
        self.owners['global-cpu-owner']={'run_id':'another'}
        with self.assertRaisesRegex(RuntimeError,'absent/changed'):r.retire(self.evidence,self.owners,self.observer)
        self.assertFalse(self.owners.writes)
        self.assertFalse(self.owners.pops)

    def test_revalidation_change_stops_release(self):
        with patch.object(r,'snapshot',side_effect=[deepcopy(self.proof),{'changed':True}]):
            with self.assertRaisesRegex(RuntimeError,'proof changed'):r.retire(self.evidence,self.owners,self.observer)
        self.assertFalse(self.owners.pops)

    def test_conflicting_terminal_marker_stops_release(self):
        self.owners['oldkey:terminal']={'foreign':'marker'}
        with self.assertRaisesRegex(RuntimeError,'conflict'):r.retire(self.evidence,self.owners,self.observer)
        self.assertFalse(self.owners.pops)

    def test_local_archive_written_before_release(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.json'
            r.retire(self.evidence,self.owners,self.observer,output=path)
            self.assertEqual(r.read_json(path),self.owners[r.ARCHIVE_KEY])


class CLITests(unittest.TestCase):
    def test_dry_run_no_connect_no_retire(self):
        with patch.object(run_ag,'verify_package',return_value={'run_id':r.RUN}) as verify, \
             patch.object(run_ag,'connect') as connect, patch.object(r,'retire') as retire:
            run_ag.main(['--dry-run'])
            verify.assert_called_once()
            connect.assert_not_called()
            retire.assert_not_called()

    def test_no_implicit_execution(self):
        with self.assertRaises(SystemExit):run_ag.main([])


if __name__=='__main__':unittest.main()
