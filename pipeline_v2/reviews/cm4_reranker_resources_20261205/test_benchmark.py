"""Independent offline checks for the isolated reranker resource benchmark."""
import hashlib
import importlib.util
import json
import os
import pickle
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('reranker_prepare_input', HERE / 'prepare_input.py')
PREP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREP)
BENCH_SPEC = importlib.util.spec_from_file_location('reranker_resource_bench', HERE / 'bench.py')
BENCH = importlib.util.module_from_spec(BENCH_SPEC)
BENCH_SPEC.loader.exec_module(BENCH)


def canonical_binding(value):
    unsigned = {key: item for key, item in value.items() if key != 'binding'}
    return hashlib.sha256(json.dumps(unsigned, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


class PrepareInputTests(unittest.TestCase):
    def test_receipt_wire_needs_no_gpu_dependency_and_client_saves_all_calls(self):
        class LibraryVersion(str):
            def __reduce_ex__(self, protocol):
                raise ModuleNotFoundError('GPU library unavailable on client')

        version = LibraryVersion('2.7.1+cu126')
        with self.assertRaises(ModuleNotFoundError):
            pickle.dumps({'runtime': {'torch': version}})
        wire = BENCH.encode_receipt({'status': 'success', 'runtime': {'torch': version},
                                     'scores': [0.2], 'input_tokens': 106})
        self.assertIs(type(wire), str)
        # Model the Modal serialization boundary in a client without this subclass.
        decoded = json.loads(pickle.loads(pickle.dumps(wire)))
        self.assertIs(type(decoded['runtime']['torch']), str)
        self.assertEqual('2.7.1+cu126', decoded['runtime']['torch'])
        entrypoint = next(value for key, value in vars(BENCH.main).items()
                          if key.startswith('_sync_original_'))
        raw_main = entrypoint.info.raw_f
        calls = []

        class CompletedCall:
            object_id = 'fc-offline-test'

            def get(self, timeout):
                return wire

        class Measure:
            def spawn(self, *args):
                calls.append(args)
                return CompletedCall()

        class FakeWorker:
            measure = Measure()

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'input.json'
            source.write_text(json.dumps({'query': 'saved search query', 'documents': ['passage']}))
            output = root / 'new-run'
            with patch.object(BENCH, 'validate_target'), patch.object(BENCH, 'ResourceBenchmark', FakeWorker):
                raw_main(str(source), str(output))
            self.assertEqual(4, len(calls))
            self.assertEqual('complete', json.loads((output / 'summary.json').read_text())['status'])
            receipts = list(output.glob('*-receipt.json'))
            self.assertEqual(4, len(receipts))
            for path in receipts:
                receipt = json.loads(path.read_text())
                self.assertEqual('2.7.1+cu126', receipt['runtime']['torch'])
                self.assertEqual([0.2], receipt['scores'])

    def test_checked_in_input_preserves_two_selected_requests(self):
        inventory_root = Path('cache/cm4-replay-postrun-audit-20261204')
        rebuilt = PREP.build(inventory_root)
        checked_in = json.loads((HERE / 'input.json').read_text(encoding='utf-8'))
        self.assertEqual(rebuilt, checked_in)
        self.assertEqual(21, rebuilt['metadata']['verified_request_count'])
        self.assertIn('not token lengths', rebuilt['metadata']['selection_note'])
        self.assertEqual(2, len(rebuilt['requests']))
        for row in rebuilt['requests']:
            saved = inventory_root / row['provenance']['artifact_path']
            prepared = json.loads(saved.read_text(encoding='utf-8'))
            self.assertEqual(prepared['query'], row['query'])
            self.assertEqual(prepared['documents'], row['documents'])
            self.assertEqual(canonical_binding(prepared), row['provenance']['binding'])

    def test_source_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact = root / 'work/items/one/prepared.json'
            artifact.parent.mkdir(parents=True)
            prepared = {'query': 'q', 'documents': ['d'], 'query_case': '001.txt'}
            prepared['binding'] = canonical_binding(prepared)
            raw = json.dumps(prepared).encode()
            artifact.write_bytes(raw)
            inventory = {'run_id': 'test', 'files': {
                'work/items/one/prepared.json': {'bytes': len(raw), 'sha256': '0' * 64}}}
            (root / 'inventory.json').write_text(json.dumps(inventory), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Source hash/size mismatch'):
                PREP.build(root)

    def test_prepared_binding_mismatch_rejected_even_if_inventory_updated(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact = root / 'work/items/one/prepared.json'
            artifact.parent.mkdir(parents=True)
            prepared = {'query': 'q', 'documents': ['d'], 'query_case': '001.txt', 'binding': 'bad'}
            raw = json.dumps(prepared).encode()
            artifact.write_bytes(raw)
            inventory = {'run_id': 'test', 'files': {
                'work/items/one/prepared.json': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}}}
            (root / 'inventory.json').write_text(json.dumps(inventory), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Prepared binding mismatch'):
                PREP.build(root)

    def test_cli_refuses_overwriting_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'existing.json'
            target.write_text('keep', encoding='utf-8')
            sample = {'metadata': {'verified_request_count': 2},
                      'requests': [{'id': 'a', 'documents': ['d'], 'selection_role': 'typical'},
                                   {'id': 'b', 'documents': ['e'], 'selection_role': 'longest'}]}
            with patch.object(sys, 'argv', ['prepare_input.py', '--output', str(target)]), \
                    patch.object(PREP, 'build', return_value=sample):
                with self.assertRaises(FileExistsError):
                    PREP.main()
            self.assertEqual('keep', target.read_text(encoding='utf-8'))

    def test_benchmark_payload_bounds_and_order(self):
        documents = ['first', 'second']
        parsed = BENCH.validate_payload({'requests': [{'query': 'saved query', 'documents': documents}]})
        self.assertEqual(['first', 'second'], parsed[0]['documents'])
        with self.assertRaisesRegex(ValueError, '1..200'):
            BENCH.validate_payload({'query': 'q', 'documents': []})
        with self.assertRaisesRegex(ValueError, '1..200'):
            BENCH.validate_payload({'query': 'q', 'documents': ['d'] * 201})
        with self.assertRaisesRegex(ValueError, 'one or two'):
            BENCH.validate_payload({'requests': [{'query': 'q', 'documents': ['d']}] * 3})

    def test_wrong_profile_fails_before_input_or_output_access(self):
        entrypoint = next(value for key, value in vars(BENCH.main).items()
                          if key.startswith('_sync_original_'))
        raw_main = entrypoint.info.raw_f
        previous = os.environ.get('MODAL_PROFILE')
        os.environ['MODAL_PROFILE'] = 'ducvan122006'
        try:
            with tempfile.TemporaryDirectory() as temp:
                output = Path(temp) / 'should-not-exist'
                with self.assertRaisesRegex(ValueError, 'vanmmm400'):
                    raw_main('missing-input.json', str(output))
                self.assertFalse(output.exists())
        finally:
            if previous is None:
                os.environ.pop('MODAL_PROFILE', None)
            else:
                os.environ['MODAL_PROFILE'] = previous

    def test_failed_first_admission_is_recorded_and_never_retried(self):
        entrypoint = next(value for key, value in vars(BENCH.main).items()
                          if key.startswith('_sync_original_'))
        raw_main = entrypoint.info.raw_f
        payload = {'requests': [{'query': 'q', 'documents': ['d']}]}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            input_path = root / 'input.json'
            input_path.write_text(json.dumps(payload), encoding='utf-8')
            output = root / 'run'
            previous = os.environ.get('MODAL_PROFILE')
            previous_environment = os.environ.get('MODAL_ENVIRONMENT')
            os.environ['MODAL_PROFILE'] = 'vanmmm400'
            os.environ['MODAL_ENVIRONMENT'] = 'main'
            calls = []

            class FailedCall:
                def spawn(self, *args):
                    calls.append(args)
                    raise RuntimeError('simulated admission failure')

            class FakeWorker:
                def __init__(self):
                    self.measure = FailedCall()

            try:
                with patch.object(BENCH, 'ResourceBenchmark', FakeWorker):
                    with self.assertRaisesRegex(RuntimeError, 'did not succeed'):
                        raw_main(str(input_path), str(output))
            finally:
                if previous is None:
                    os.environ.pop('MODAL_PROFILE', None)
                else:
                    os.environ['MODAL_PROFILE'] = previous
                if previous_environment is None:
                    os.environ.pop('MODAL_ENVIRONMENT', None)
                else:
                    os.environ['MODAL_ENVIRONMENT'] = previous_environment

            self.assertEqual(1, len(calls))
            self.assertTrue((output / 'request-01-warmup-admission.json').exists())
            self.assertTrue((output / 'request-01-warmup-receipt.json').exists())
            self.assertFalse((output / 'request-01-warmup-submission.json').exists())
            self.assertEqual('transport_or_startup_unknown',
                             json.loads((output / 'request-01-warmup-receipt.json').read_text())['status'])
            self.assertEqual('stopped', json.loads((output / 'summary.json').read_text())['status'])


if __name__ == '__main__':
    unittest.main()
