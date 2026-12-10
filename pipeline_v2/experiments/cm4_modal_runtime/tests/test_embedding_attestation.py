"""Strict standalone embedding pins and saved paid-response local attestation."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.retrieval.common import M3Error
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import standalone_embedding_implementation
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.providers import (
    EMBEDDING_ATTESTATION_PATHS, ModalEmbedding,
)


ROOT = Path(__file__).resolve().parents[4]
CASE = ROOT / 'cache/cm4-spanfix-10cases-20261210/cases/01-024310'


def fixture(root):
    pins = {}
    files = {}
    for index, name in enumerate(EMBEDDING_ATTESTATION_PATHS):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(('PINNED = ' + str(index)).encode())
        pins[name] = sha256(path.read_bytes()).hexdigest()
        files[name] = {'sha256': pins[name], 'bytes': path.stat().st_size}
    full = {'profile': {'embedding': {'model': 'semantics-only'}}, 'implementation': pins}
    path = root / 'pipeline_v2/artifacts/full/manifest.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(full), encoding='utf-8')
    manifest = {'files': files, 'retrieval': {'full_run': 'pipeline_v2/artifacts/full',
                'expected_snapshot': {'full_manifest_sha256': storage.digest(path)}}}
    return manifest, pins, full, path


class EmbeddingAttestationTests(unittest.TestCase):
    def test_top_level_full_manifest_pins_are_used_without_nested_profile_implementation(self):
        with TemporaryDirectory() as temp:
            manifest, pins, _, _ = fixture(Path(temp))
            self.assertEqual(standalone_embedding_implementation(temp, manifest), pins)

    def test_missing_pins_fail_closed_even_with_untrusted_nested_profile_fallback(self):
        with TemporaryDirectory() as temp:
            manifest, pins, full, path = fixture(Path(temp))
            full.pop('implementation')
            full['profile']['embedding']['implementation'] = pins
            path.write_text(json.dumps(full), encoding='utf-8')
            manifest['retrieval']['expected_snapshot']['full_manifest_sha256'] = storage.digest(path)
            with self.assertRaisesRegex(HarnessError, 'missing embedding implementation'):
                standalone_embedding_implementation(temp, manifest)

    def test_manifest_declaration_local_file_and_sealed_full_hash_drift_are_rejected(self):
        for mutation in ('declaration', 'local_file', 'full_hash', 'size'):
            with self.subTest(mutation=mutation), TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, _ = fixture(root)
                name = EMBEDDING_ATTESTATION_PATHS[0]
                if mutation == 'declaration':
                    manifest['files'].pop(name)
                elif mutation == 'local_file':
                    (root / name).write_bytes(b'changed local code')
                elif mutation == 'size':
                    manifest['files'][name]['bytes'] += 1
                else:
                    manifest['retrieval']['expected_snapshot']['full_manifest_sha256'] = '0' * 64
                with self.assertRaises(HarnessError):
                    standalone_embedding_implementation(root, manifest)

    def test_missing_or_malformed_validation_pins_block_before_handle_or_spawn(self):
        for code in ({}, {name: 'not-a-sha' for name in EMBEDDING_ATTESTATION_PATHS}, None):
            with self.subTest(code=code):
                provider = ModalEmbedding({}, None, code, 'fu-test')
                provider.handle = Mock(side_effect=AssertionError('must not lookup or submit'))
                with self.assertRaisesRegex(HarnessError, 'requires pinned V2'):
                    provider.submit({'texts': ['query text']})
                provider.handle.assert_not_called()


@unittest.skipUnless((CASE / 'work/helper-rpc/calls').exists(), 'saved paid incident artifacts not available')
class SavedEmbeddingIncidentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipeline_v2.passages import PinnedTokenizer
        cls.plan = storage.read(CASE / 'PLAN.json')
        cls.manifest = deepcopy(cls.plan['manifest'])
        # Model the new declared inventory without editing the old sealed plan.
        for name in EMBEDDING_ATTESTATION_PATHS:
            path = ROOT / name
            cls.manifest['files'][name] = {'sha256': storage.digest(path), 'bytes': path.stat().st_size}
        cls.pins = standalone_embedding_implementation(ROOT, cls.manifest)
        cls.profile = json.loads((ROOT / cls.manifest['retrieval']['full_run'] / 'manifest.json').read_bytes())['profile']
        cls.tokenizer = PinnedTokenizer(ROOT, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        cls.calls = sorted((CASE / 'work/helper-rpc/calls').iterdir())

    def test_saved_success_raw_passes_strict_attestation_and_rejects_descriptor_or_input_changes(self):
        folder = CASE / 'work/helper-rpc/calls/d3b59e2e3f032ce7'
        raw = storage.read(folder / 'raw.json')
        admission = storage.read(folder / 'admission.json')
        provider = ModalEmbedding(self.profile, self.tokenizer, self.pins, 'fu-unused')
        provider.handle = Mock(side_effect=AssertionError('offline validation only'))
        provider.validate(raw, admission['payload'])
        for field in ('engine_sha256', 'wrapper_sha256'):
            changed = deepcopy(raw)
            changed['descriptor'][field] = '0' * 64
            with self.subTest(field=field), self.assertRaises(M3Error):
                provider.validate(changed, admission['payload'])
        changed_payload = deepcopy(admission['payload'])
        changed_payload['texts'][0] += ' changed'
        with self.assertRaises(M3Error):
            provider.validate(raw, changed_payload)
        provider.handle.assert_not_called()
        receipt = storage.read(folder / 'receipt.json')
        self.assertEqual(receipt['status'], 'invalid')
        self.assertEqual(receipt['error_type'], 'KeyError')

    def test_all_eight_original_payloads_keep_call_keys_and_match_local_token_reservations(self):
        from pipeline_v2.retrieval.runtime import render_query
        self.assertEqual(len(self.calls), 8)
        total = 0
        call_ids = set()
        for folder in self.calls:
            admission = storage.read(folder / 'admission.json')
            submission = storage.read(folder / 'submission.json')
            payload = admission['payload']
            self.assertEqual(admission['payload_sha256'], fingerprint(payload))
            self.assertEqual(admission['request_id'], fingerprint(['embedding', payload]))
            self.assertEqual(submission['request_id'], admission['request_id'])
            self.assertEqual(payload['binding']['implementation'], {})
            ids = [self.tokenizer.backend.encode(render_query(text, self.profile), add_special_tokens=True).ids
                   for text in payload['texts']]
            self.assertTrue(all(row and row[-1] == 151643 and len(row) <= 448 for row in ids))
            tokens = sum(map(len, ids))
            self.assertEqual(tokens, admission['reservation']['input_tokens'])
            total += tokens
            call_ids.add(submission['call_id'])
        self.assertEqual(total, 570)
        self.assertEqual(len(call_ids), 8)


if __name__ == '__main__':
    unittest.main()
