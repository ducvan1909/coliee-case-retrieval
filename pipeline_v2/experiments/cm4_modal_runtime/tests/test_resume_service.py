from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints, digest
from pipeline_v2.deployments.modal_cm4_runtime.resume_service import (
    verified_source_checkpoint, claim_successor, validate_config, SOURCE_CONFIG_SHA256)


class MemoryOwners:
    def __init__(self, entries):
        self.entries = deepcopy(entries)

    def get(self, key):
        return self.entries.get(key)

    def put(self, key, value, *, skip_if_exists=False):
        if skip_if_exists and key in self.entries:
            return False
        self.entries[key] = deepcopy(value)
        return True


class ResumeServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root/'state'
        self.work = self.root/'original-work'
        self.work.mkdir()
        (self.work/'native-result.json').write_bytes(b'{"status":"synthetic"}')
        self.source_id = 'synthetic-source'
        self.source_hash = 'a'*64
        self.cp = Checkpoints(self.state/'runs'/self.source_id, {'work': self.work,
            'm3_runtime': self.root/'original-m3'}, lambda: None,
            {'bundle_sha256': self.source_hash, 'run_id': self.source_id})
        for _ in range(20):
            self.cp.write('synthetic checkpoint; not real smoke887')
        self.contract = {'source_run_id': self.source_id, 'source_manifest_sha256': self.source_hash,
            'source_generation': 20, 'source_checkpoint_sha256': digest(
                self.cp.destination/'generations/00000000000000000020.json')}

    def test_source_generation_restores_without_writing_original(self):
        paths = [p for p in self.cp.destination.rglob('*') if p.is_file()]
        before = {str(p): digest(p) for p in paths}
        value = verified_source_checkpoint(self.state, self.root/'restored-work', self.root/'restored-m3', self.contract)
        self.assertEqual(value['ordinal'], 20)
        self.assertEqual((self.root/'restored-work/native-result.json').read_bytes(), (self.work/'native-result.json').read_bytes())
        self.assertEqual(before, {str(p): digest(p) for p in paths})

    def test_later_generation_never_rewinds_to20(self):
        self.cp.write('later source activity')
        with self.assertRaisesRegex(ValueError, 'latest generation'):
            verified_source_checkpoint(self.state, self.root/'restore', self.root/'m3', self.contract)

    def test_corrupt_source_blob_rejected_before_restore(self):
        blob = next((self.cp.destination/'blobs').iterdir())
        blob.write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            verified_source_checkpoint(self.state, self.root/'restore', self.root/'m3', self.contract)
        self.assertFalse((self.root/'restore').exists())

    def test_source_m3_attempt_must_not_be_silently_discarded(self):
        m3 = self.root/'original-m3'
        m3.mkdir()
        (m3/'unknown-attempt.json').write_bytes(b'{"unknown":true}')
        self.cp.write('synthetic unexpected M3')
        contract = {**self.contract, 'source_generation': 21,
            'source_checkpoint_sha256': digest(self.cp.destination/'generations/00000000000000000021.json')}
        with self.assertRaisesRegex(ValueError, 'M3 attempts'):
            verified_source_checkpoint(self.state, self.root/'restore', self.root/'m3', contract)

    def test_successor_grant_consumes_source_once_without_changing_original(self):
        old = {'run_id': 'old-run', 'manifest_sha256': 'a'*64, 'spec_sha256': SOURCE_CONFIG_SHA256}
        owners = MemoryOwners({'native-grant:parent': old})
        config = {'source_native_grant': old, 'source_contract': {
            'source_checkpoint_sha256': 'b'*64, 'source_run_id': 'old-run'},
            'target_run_id': 'new-run', 'manifest_sha256': 'c'*64}
        proof = {'controller_baseline': {'requests': 224}, 'controller_budget': {'max_requests': 1329}}
        grant = claim_successor(owners, 'parent', config, proof)
        self.assertFalse(grant['value']['allowance_reset'])
        self.assertEqual(owners.get('native-grant:parent'), old)
        for changed in (config, {**config, 'target_run_id': 'another-run'},
                        {**config, 'manifest_sha256': 'd'*64}):
            with self.assertRaises(RuntimeError):
                claim_successor(owners, 'parent', changed, proof)
        self.assertEqual(owners.get('native-grant:parent'), old)

    def test_full_config_requires_new_run_real_hash_and_exactremaining_scope(self):
        contract = {'source_run_id': 'cpu-mount-20261129-201223',
            'source_bundle_id': '188d41bd41447fa4647d689a', 'source_manifest_sha256': 'a'*64,
            'source_generation': 20, 'source_checkpoint_sha256': 'b'*64}
        value = {'version': 'cm4-cloud-full-launch-v1', 'allow_provider_execution': True,
            'fresh_case_restart_authorized': False, 'manifest_sha256': 'c'*64, 'target_run_id': 'new-run',
            'source_contract': contract, 'source_native_grant': {'run_id': contract['source_run_id'],
                'manifest_sha256': 'a'*64, 'spec_sha256': SOURCE_CONFIG_SHA256},
            'max_new_controller_calls': 1105, 'allow_materialization': True}
        validate_config(value, 'c'*64, 'new-run')
        for patch in ({'max_new_controller_calls': 1109}, {'allow_materialization': False},
                      {'source_contract': {**contract, 'source_checkpoint_sha256': None}},
                      {'target_run_id': contract['source_run_id']}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                changed = {**value, **patch}
                validate_config(changed, 'c'*64, changed['target_run_id'])


if __name__ == '__main__':
    unittest.main()
